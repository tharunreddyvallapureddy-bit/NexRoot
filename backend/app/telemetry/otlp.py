import hashlib
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException

from app.database.db import db_session
from app.schemas.trace import SpanIn, TraceIngestResponse
from app.telemetry.processor import ingest_spans


def hash_token(token: str) -> str:
    """Hash an ingestion token with SHA-256 so plaintext secrets are never stored."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def authenticate_connection(
    authorization: Optional[str],
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Validate Bearer token against stored connection token_hash."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid Authorization header. Expected 'Bearer <token>'.",
        )

    raw_token = authorization.split(" ", 1)[1].strip()
    if not raw_token:
        raise HTTPException(status_code=401, detail="Empty ingestion token.")

    t_hash = hash_token(raw_token)
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM connections WHERE token_hash = ?",
            (t_hash,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="Invalid ingestion token.")
        if row["status"] == "revoked":
            raise HTTPException(status_code=401, detail="Connection credentials have been revoked.")
        return dict(row)


def _decode_otlp_value(val: Any) -> Any:
    if not isinstance(val, dict):
        return val
    for key in ("stringValue", "intValue", "doubleValue", "boolValue"):
        if key in val:
            v = val[key]
            if key == "intValue":
                try:
                    return int(v)
                except Exception:
                    return v
            return v
    if "arrayValue" in val and isinstance(val["arrayValue"], dict):
        return [_decode_otlp_value(x) for x in val["arrayValue"].get("values", [])]
    return val


def _parse_attributes(attrs: Any) -> Dict[str, Any]:
    if isinstance(attrs, dict):
        return attrs
    if isinstance(attrs, list):
        out: Dict[str, Any] = {}
        for item in attrs:
            if isinstance(item, dict) and "key" in item:
                out[str(item["key"])] = _decode_otlp_value(item.get("value"))
        return out
    return {}


def parse_otlp_trace_payload(payload: Dict[str, Any]) -> List[SpanIn]:
    """Parse standard OTLP/HTTP JSON (resourceSpans -> scopeSpans -> spans) into SpanIn objects."""
    spans_out: List[SpanIn] = []
    resource_spans = payload.get("resourceSpans") or payload.get("resource_spans") or []

    for rs in resource_spans:
        res_attrs = _parse_attributes(
            (rs.get("resource") or {}).get("attributes", {})
        )
        service_name = str(res_attrs.get("service.name") or "").strip()

        scope_spans = rs.get("scopeSpans") or rs.get("scope_spans") or rs.get("instrumentationLibrarySpans") or []
        for ss in scope_spans:
            for sp in ss.get("spans", []):
                trace_id = str(sp.get("traceId") or sp.get("trace_id") or "").strip()
                span_id = str(sp.get("spanId") or sp.get("span_id") or "").strip()
                parent_raw = sp.get("parentSpanId") or sp.get("parent_span_id")
                parent_span_id = str(parent_raw).strip() if parent_raw else None
                if parent_span_id == "":
                    parent_span_id = None

                op_name = str(sp.get("name") or sp.get("operation_name") or "unknown_op")
                start_ns = int(sp.get("startTimeUnixNano") or sp.get("start_time_ns") or 0)
                end_ns = int(sp.get("endTimeUnixNano") or sp.get("end_time_ns") or start_ns)

                status_obj = sp.get("status") or {}
                code = status_obj.get("code", 0)
                is_err = code in (2, "STATUS_CODE_ERROR", "ERROR", "error")
                err_msg = status_obj.get("message") if is_err else None

                # Check span events for exception/error messages
                if not err_msg:
                    for ev in sp.get("events", []):
                        if str(ev.get("name", "")).lower() in {"exception", "error"}:
                            ev_attrs = _parse_attributes(ev.get("attributes", {}))
                            err_msg = str(
                                ev_attrs.get("exception.message")
                                or ev_attrs.get("message")
                                or "Span exception event"
                            )
                            is_err = True
                            break

                sp_attrs = _parse_attributes(sp.get("attributes", {}))
                if not service_name:
                    service_name = str(sp_attrs.get("service.name") or "").strip()

                if trace_id and span_id:
                    spans_out.append(
                        SpanIn(
                            trace_id=trace_id,
                            span_id=span_id,
                            parent_span_id=parent_span_id,
                            service_name=service_name,
                            operation_name=op_name,
                            start_time_ns=start_ns,
                            end_time_ns=end_ns,
                            status="error" if is_err else "ok",
                            error_message=err_msg,
                            attributes=sp_attrs,
                        )
                    )
    return spans_out


def process_otlp_payload(
    payload: Dict[str, Any],
    authorization: Optional[str],
    db_path: Optional[str] = None,
) -> Tuple[Dict[str, Any], TraceIngestResponse]:
    """Authenticate OTLP payload, deduplicate spans, discover services/deps, and ingest."""
    conn_info = authenticate_connection(authorization, db_path=db_path)
    connection_id = conn_info["connection_id"]
    organization_id = conn_info.get("organization_id") or "DEFAULT"
    environment = conn_info["environment"]

    spans = parse_otlp_trace_payload(payload)
    if not spans:
        raise HTTPException(status_code=400, detail="No valid OTLP spans found in payload.")

    # Deduplicate spans already stored in SQLite for this organization
    with db_session(db_path) as conn:
        existing_ids = {
            r["span_id"]
            for r in conn.execute(
                f"SELECT span_id FROM spans WHERE organization_id = ? AND span_id IN ({','.join('?' for _ in spans)})",
                [organization_id, *[s.span_id for s in spans]],
            ).fetchall()
        }

    new_spans = [s for s in spans if s.span_id not in existing_ids]
    if not new_spans:
        return conn_info, TraceIngestResponse(
            ingested_traces=0,
            ingested_spans=0,
            telemetry_source="real",
            traces=[],
        )

    ingest_res = ingest_spans(
        new_spans,
        telemetry_source="real",
        organization_id=organization_id,
        db_path=db_path,
    )
    now_iso = datetime.now(timezone.utc).isoformat()
    span_map = {s.span_id: s for s in new_spans}

    has_incomplete = any(not t.is_complete for t in ingest_res.traces)
    new_status = "incomplete_traces" if has_incomplete else "connected"

    with db_session(db_path) as conn:
        # Update connection telemetry stats
        conn.execute(
            """
            UPDATE connections
            SET status = ?,
                traces_received = traces_received + ?,
                spans_received = spans_received + ?,
                last_telemetry_at = ?
            WHERE connection_id = ?
            """,
            (
                new_status,
                ingest_res.ingested_traces,
                ingest_res.ingested_spans,
                now_iso,
                connection_id,
            ),
        )

        # Register discovered services for this connection
        for sp in new_spans:
            svc = sp.service_name or "unknown"
            conn.execute(
                """
                INSERT INTO connection_services (organization_id, connection_id, service_name, environment, span_count, last_seen)
                VALUES (?, ?, ?, ?, 1, ?)
                ON CONFLICT(connection_id, service_name) DO UPDATE SET
                    span_count = connection_services.span_count + 1,
                    last_seen = excluded.last_seen
                """,
                (organization_id, connection_id, svc, environment, now_iso),
            )

            # Register parent -> child service dependency when both spans are present
            if sp.parent_span_id and sp.parent_span_id in span_map:
                parent = span_map[sp.parent_span_id]
                parent_svc = parent.service_name or "unknown"
                if parent_svc != svc:
                    dur_ms = max(0.0, (sp.end_time_ns - sp.start_time_ns) / 1_000_000.0)
                    err_inc = 1 if sp.status == "error" else 0
                    conn.execute(
                        """
                        INSERT INTO connection_dependencies (
                            organization_id, connection_id, source_service, destination_service,
                            call_count, error_count, average_latency
                        ) VALUES (?, ?, ?, ?, 1, ?, ?)
                        ON CONFLICT(connection_id, source_service, destination_service) DO UPDATE SET
                            average_latency = (
                                (connection_dependencies.average_latency * connection_dependencies.call_count) + excluded.average_latency
                            ) / (connection_dependencies.call_count + 1),
                            call_count = connection_dependencies.call_count + 1,
                            error_count = connection_dependencies.error_count + excluded.error_count
                        """,
                        (organization_id, connection_id, parent_svc, svc, err_inc, dur_ms),
                    )

    if ingest_res.ingested_spans > 0:
        from app.telemetry.live_tracker import process_live_telemetry_update

        process_live_telemetry_update(
            organization_id=organization_id,
            telemetry_source="real",
            ingested_traces=ingest_res.ingested_traces,
            ingested_spans=ingest_res.ingested_spans,
            db_path=db_path,
        )

    return conn_info, ingest_res
