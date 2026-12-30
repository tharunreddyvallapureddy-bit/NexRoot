import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.database.db import db_session
from app.schemas.trace import (
    SpanIn,
    SpanOut,
    TelemetrySource,
    TraceDetailOut,
    TraceIngestResponse,
    TraceIngestSummary,
    TraceSummaryOut,
)
from app.telemetry.timing import compute_trace_timings
from app.telemetry.validator import validate_trace_spans


def _ns_to_ms(ns: int) -> float:
    return round(max(0, ns) / 1_000_000.0, 3)


def _ns_to_iso(ns: int) -> str:
    return datetime.fromtimestamp(ns / 1_000_000_000.0, tz=timezone.utc).isoformat()


def ingest_spans(
    spans: List[SpanIn],
    telemetry_source: TelemetrySource = "real",
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> TraceIngestResponse:
    """Group incoming spans by trace_id, validate, extract dependencies/metrics, and store in SQLite."""
    grouped: Dict[str, List[SpanIn]] = defaultdict(list)
    for span in spans:
        grouped[span.trace_id].append(span)

    trace_summaries: List[TraceIngestSummary] = []

    with db_session(db_path) as conn:
        for trace_id, trace_spans in grouped.items():
            validation = validate_trace_spans(trace_id, trace_spans)

            span_map: Dict[str, SpanIn] = {s.span_id: s for s in trace_spans}
            root_spans = [s for s in trace_spans if s.parent_span_id is None]
            root_span = (
                min(root_spans, key=lambda s: s.start_time_ns)
                if root_spans
                else min(trace_spans, key=lambda s: s.start_time_ns)
            )

            trace_start_ns = min(s.start_time_ns for s in trace_spans)
            trace_end_ns = max(s.end_time_ns for s in trace_spans)
            trace_duration_ms = _ns_to_ms(trace_end_ns - trace_start_ns)
            error_count = sum(1 for s in trace_spans if s.status == "error")
            trace_status = "error" if error_count > 0 else "ok"
            notes_text = " | ".join(validation.missing_span_notes) if validation.missing_span_notes else None

            # Upsert trace record
            conn.execute(
                """
                INSERT INTO traces (
                    trace_id, organization_id, root_service, root_operation, start_time_ns, end_time_ns,
                    duration_ms, span_count, error_count, status, is_complete,
                    completeness_score, missing_span_notes, telemetry_source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(trace_id) DO UPDATE SET
                    organization_id = excluded.organization_id,
                    root_service = excluded.root_service,
                    root_operation = excluded.root_operation,
                    start_time_ns = excluded.start_time_ns,
                    end_time_ns = excluded.end_time_ns,
                    duration_ms = excluded.duration_ms,
                    span_count = excluded.span_count,
                    error_count = excluded.error_count,
                    status = excluded.status,
                    is_complete = excluded.is_complete,
                    completeness_score = excluded.completeness_score,
                    missing_span_notes = excluded.missing_span_notes,
                    telemetry_source = excluded.telemetry_source
                """,
                (
                    trace_id,
                    organization_id,
                    root_span.service_name or "unknown",
                    root_span.operation_name,
                    trace_start_ns,
                    trace_end_ns,
                    trace_duration_ms,
                    len(trace_spans),
                    error_count,
                    trace_status,
                    1 if validation.is_complete else 0,
                    validation.completeness_score,
                    notes_text,
                    telemetry_source,
                ),
            )

            # Compute local processing & waiting times using interval union
            timings = compute_trace_timings(trace_spans)

            # Persist spans and collect per-service metrics
            service_durations: Dict[str, List[float]] = defaultdict(list)
            service_locals: Dict[str, List[float]] = defaultdict(list)
            service_waits: Dict[str, List[float]] = defaultdict(list)
            service_errors: Dict[str, int] = defaultdict(int)
            service_latest_ns: Dict[str, int] = {}
            service_resources: Dict[str, Dict[str, Optional[float]]] = {}

            for span in trace_spans:
                svc_name = span.service_name or "unknown"
                t_res = timings[span.span_id]
                duration_ms = t_res.duration_ms
                conn.execute(
                    """
                    INSERT INTO spans (
                        span_id, trace_id, organization_id, parent_span_id, service_name, operation_name,
                        start_time_ns, end_time_ns, duration_ms, local_processing_ms,
                        waiting_time_ms, inferred_waiting_ms, status, error_message,
                        attributes_json, telemetry_source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(span_id) DO UPDATE SET
                        trace_id = excluded.trace_id,
                        organization_id = excluded.organization_id,
                        parent_span_id = excluded.parent_span_id,
                        service_name = excluded.service_name,
                        operation_name = excluded.operation_name,
                        start_time_ns = excluded.start_time_ns,
                        end_time_ns = excluded.end_time_ns,
                        duration_ms = excluded.duration_ms,
                        local_processing_ms = excluded.local_processing_ms,
                        waiting_time_ms = excluded.waiting_time_ms,
                        inferred_waiting_ms = excluded.inferred_waiting_ms,
                        status = excluded.status,
                        error_message = excluded.error_message,
                        attributes_json = excluded.attributes_json,
                        telemetry_source = excluded.telemetry_source
                    """,
                    (
                        span.span_id,
                        span.trace_id,
                        organization_id,
                        span.parent_span_id,
                        svc_name,
                        span.operation_name,
                        span.start_time_ns,
                        span.end_time_ns,
                        duration_ms,
                        t_res.local_processing_ms,
                        t_res.waiting_time_ms,
                        t_res.inferred_waiting_ms,
                        span.status,
                        span.error_message,
                        json.dumps(span.attributes),
                        telemetry_source,
                    ),
                )

                service_durations[svc_name].append(duration_ms)
                service_locals[svc_name].append(t_res.local_processing_ms)
                service_waits[svc_name].append(t_res.waiting_time_ms)
                if span.status == "error":
                    service_errors[svc_name] += 1
                service_latest_ns[svc_name] = max(
                    service_latest_ns.get(svc_name, 0), span.end_time_ns
                )

                cpu_val = span.attributes.get("system.cpu.utilization") or span.attributes.get("cpu_usage")
                mem_val = span.attributes.get("system.memory.utilization") or span.attributes.get("memory_usage")
                if cpu_val is not None or mem_val is not None:
                    service_resources[svc_name] = {
                        "cpu": float(cpu_val) if cpu_val is not None else None,
                        "memory": float(mem_val) if mem_val is not None else None,
                    }

                # Record observed service-to-service dependency only from actual parent-child span link
                if span.parent_span_id and span.parent_span_id in span_map:
                    parent_span = span_map[span.parent_span_id]
                    parent_svc = parent_span.service_name or "unknown"
                    if parent_svc != svc_name:
                        is_err = 1 if span.status == "error" else 0
                        conn.execute(
                            """
                            INSERT INTO service_dependencies (
                                organization_id, source_service, target_service, call_count, error_count,
                                avg_latency_ms, telemetry_source, last_observed_at
                            ) VALUES (?, ?, ?, 1, ?, ?, ?, ?)
                            ON CONFLICT(organization_id, source_service, target_service, telemetry_source) DO UPDATE SET
                                avg_latency_ms = (
                                    (service_dependencies.avg_latency_ms * service_dependencies.call_count) + excluded.avg_latency_ms
                                ) / (service_dependencies.call_count + 1),
                                call_count = service_dependencies.call_count + 1,
                                error_count = service_dependencies.error_count + excluded.error_count,
                                last_observed_at = excluded.last_observed_at
                            """,
                            (
                                organization_id,
                                parent_svc,
                                svc_name,
                                is_err,
                                duration_ms,
                                telemetry_source,
                                _ns_to_iso(span.end_time_ns),
                            ),
                        )

            # Upsert services & append service_metrics
            for svc_name, durations in service_durations.items():
                avg_dur = round(sum(durations) / len(durations), 3)
                avg_local = round(sum(service_locals[svc_name]) / len(service_locals[svc_name]), 3)
                avg_wait = round(sum(service_waits[svc_name]) / len(service_waits[svc_name]), 3)
                err_cnt = service_errors[svc_name]
                err_rate = round(err_cnt / len(durations), 4)
                ts_iso = _ns_to_iso(service_latest_ns[svc_name])
                res = service_resources.get(svc_name, {})
                cpu = res.get("cpu")
                mem = res.get("memory")

                conn.execute(
                    """
                    INSERT INTO services (
                        organization_id, name, display_name, avg_response_time_ms, avg_local_processing_ms,
                        avg_waiting_time_ms, error_rate, cpu_usage, memory_usage,
                        last_seen_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                    ON CONFLICT(organization_id, name) DO UPDATE SET
                        avg_response_time_ms = excluded.avg_response_time_ms,
                        avg_local_processing_ms = excluded.avg_local_processing_ms,
                        avg_waiting_time_ms = excluded.avg_waiting_time_ms,
                        error_rate = excluded.error_rate,
                        cpu_usage = COALESCE(excluded.cpu_usage, services.cpu_usage),
                        memory_usage = COALESCE(excluded.memory_usage, services.memory_usage),
                        last_seen_at = excluded.last_seen_at,
                        updated_at = datetime('now')
                    """,
                    (
                        organization_id,
                        svc_name,
                        svc_name.replace("-", " ").title(),
                        avg_dur,
                        avg_local,
                        avg_wait,
                        err_rate,
                        cpu,
                        mem,
                        ts_iso,
                    ),
                )

                conn.execute(
                    """
                    INSERT INTO service_metrics (
                        organization_id, service_name, timestamp, response_time_ms, local_processing_ms,
                        waiting_time_ms, error_rate, request_count, cpu_usage, memory_usage,
                        telemetry_source
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        organization_id,
                        svc_name,
                        ts_iso,
                        avg_dur,
                        avg_local,
                        avg_wait,
                        err_rate,
                        len(durations),
                        cpu,
                        mem,
                        telemetry_source,
                    ),
                )

            trace_summaries.append(
                TraceIngestSummary(
                    trace_id=trace_id,
                    span_count=len(trace_spans),
                    error_count=error_count,
                    duration_ms=trace_duration_ms,
                    status=trace_status,
                    is_complete=validation.is_complete,
                    completeness_score=validation.completeness_score,
                    missing_span_notes=validation.missing_span_notes,
                )
            )

    return TraceIngestResponse(
        ingested_traces=len(trace_summaries),
        ingested_spans=len(spans),
        telemetry_source=telemetry_source,
        traces=trace_summaries,
    )


def list_traces(
    status: Optional[str] = None,
    telemetry_source: Optional[str] = None,
    is_complete: Optional[bool] = None,
    service_name: Optional[str] = None,
    organization_id: Optional[str] = None,
    allowed_services: Optional[List[str]] = None,
    limit: int = 50,
    offset: int = 0,
    db_path: Optional[str] = None,
) -> List[TraceSummaryOut]:
    """Query stored traces with optional filters."""
    clauses: List[str] = []
    params: List[Any] = []

    if organization_id:
        clauses.append("t.organization_id = ?")
        params.append(organization_id)
    if allowed_services is not None:
        if not allowed_services:
            return []
        placeholders = ",".join("?" for _ in allowed_services)
        clauses.append(
            f"EXISTS (SELECT 1 FROM spans s WHERE s.trace_id = t.trace_id AND s.service_name IN ({placeholders}))"
        )
        params.extend(allowed_services)
    if status:
        clauses.append("t.status = ?")
        params.append(status)
    if telemetry_source:
        clauses.append("t.telemetry_source = ?")
        params.append(telemetry_source)
    if is_complete is not None:
        clauses.append("t.is_complete = ?")
        params.append(1 if is_complete else 0)
    if service_name:
        clauses.append(
            "EXISTS (SELECT 1 FROM spans s WHERE s.trace_id = t.trace_id AND s.service_name = ?)"
        )
        params.append(service_name)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT t.*
        FROM traces t
        {where_sql}
        ORDER BY t.start_time_ns DESC
        LIMIT ? OFFSET ?
    """
    params.extend([limit, offset])

    with db_session(db_path) as conn:
        rows = conn.execute(query, params).fetchall()

    return [
        TraceSummaryOut(
            trace_id=r["trace_id"],
            root_service=r["root_service"],
            root_operation=r["root_operation"],
            start_time_ns=r["start_time_ns"],
            end_time_ns=r["end_time_ns"],
            duration_ms=r["duration_ms"],
            span_count=r["span_count"],
            error_count=r["error_count"],
            status=r["status"],
            is_complete=bool(r["is_complete"]),
            completeness_score=r["completeness_score"],
            missing_span_notes=r["missing_span_notes"],
            telemetry_source=r["telemetry_source"],
            created_at=r["created_at"],
        )
        for r in rows
    ]


def get_trace_detail(
    trace_id: str,
    organization_id: Optional[str] = None,
    db_path: Optional[str] = None,
) -> Optional[TraceDetailOut]:
    """Fetch a single trace and its ordered spans."""
    with db_session(db_path) as conn:
        if organization_id:
            trace_row = conn.execute(
                "SELECT * FROM traces WHERE trace_id = ? AND organization_id = ?",
                (trace_id, organization_id),
            ).fetchone()
        else:
            trace_row = conn.execute(
                "SELECT * FROM traces WHERE trace_id = ?", (trace_id,)
            ).fetchone()
        if not trace_row:
            return None

        span_rows = conn.execute(
            "SELECT * FROM spans WHERE trace_id = ? ORDER BY start_time_ns ASC",
            (trace_id,),
        ).fetchall()

    spans = [
        SpanOut(
            span_id=s["span_id"],
            trace_id=s["trace_id"],
            parent_span_id=s["parent_span_id"],
            service_name=s["service_name"],
            operation_name=s["operation_name"],
            start_time_ns=s["start_time_ns"],
            end_time_ns=s["end_time_ns"],
            duration_ms=s["duration_ms"],
            local_processing_ms=s["local_processing_ms"],
            waiting_time_ms=s["waiting_time_ms"],
            inferred_waiting_ms=s["inferred_waiting_ms"],
            status=s["status"],
            error_message=s["error_message"],
            attributes=json.loads(s["attributes_json"]) if s["attributes_json"] else {},
            telemetry_source=s["telemetry_source"],
        )
        for s in span_rows
    ]

    return TraceDetailOut(
        trace_id=trace_row["trace_id"],
        root_service=trace_row["root_service"],
        root_operation=trace_row["root_operation"],
        start_time_ns=trace_row["start_time_ns"],
        end_time_ns=trace_row["end_time_ns"],
        duration_ms=trace_row["duration_ms"],
        span_count=trace_row["span_count"],
        error_count=trace_row["error_count"],
        status=trace_row["status"],
        is_complete=bool(trace_row["is_complete"]),
        completeness_score=trace_row["completeness_score"],
        missing_span_notes=trace_row["missing_span_notes"],
        telemetry_source=trace_row["telemetry_source"],
        created_at=trace_row["created_at"],
        spans=spans,
    )
