import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Request

from app.database.db import db_session
from app.schemas.connection import (
    ConnectionCreateRequest,
    ConnectionCreateResponse,
    ConnectionOut,
    ConnectionServiceOut,
    ConnectionVerifyResponse,
    RecentTelemetryItem,
    TelemetryStatusResponse,
)
from app.telemetry.otlp import hash_token, process_otlp_payload

router = APIRouter(tags=["Connect Infrastructure & OTLP"])
otlp_root_router = APIRouter(tags=["OTLP Receiver"])


def _fetch_connection_out(conn, row) -> ConnectionOut:
    cid = row["connection_id"]
    svc_cnt = conn.execute(
        "SELECT COUNT(*) AS c FROM connection_services WHERE connection_id = ?", (cid,)
    ).fetchone()["c"]
    dep_cnt = conn.execute(
        "SELECT COUNT(*) AS c FROM connection_dependencies WHERE connection_id = ?", (cid,)
    ).fetchone()["c"]

    return ConnectionOut(
        connection_id=cid,
        connection_name=row["connection_name"],
        environment=row["environment"],
        connection_method=row["connection_method"],
        language=row["language"],
        framework=row["framework"],
        target_service=row["target_service"],
        token_prefix=row["token_prefix"],
        status=row["status"],
        services_discovered=int(svc_cnt),
        dependencies_discovered=int(dep_cnt),
        traces_received=int(row["traces_received"] or 0),
        spans_received=int(row["spans_received"] or 0),
        auth_failures=int(row["auth_failures"] or 0),
        last_telemetry_at=row["last_telemetry_at"],
        created_at=row["created_at"],
        revoked_at=row["revoked_at"],
    )


@router.post("/connections", response_model=ConnectionCreateResponse)
def create_connection(
    payload: ConnectionCreateRequest,
    request: Request,
) -> ConnectionCreateResponse:
    """Create a new infrastructure connection and issue a one-time Bearer ingestion token."""
    conn_id = f"conn-{uuid.uuid4().hex[:8]}"
    raw_token = f"nxr_{secrets.token_urlsafe(24)}"
    t_hash = hash_token(raw_token)
    t_prefix = raw_token[:10] + "..."
    now_iso = datetime.now(timezone.utc).isoformat()

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO connections (
                connection_id, connection_name, environment, connection_method,
                language, framework, target_service, token_hash, token_prefix,
                status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'waiting_for_telemetry', ?)
            """,
            (
                conn_id,
                payload.connection_name,
                payload.environment,
                payload.connection_method,
                payload.language,
                payload.framework,
                payload.target_service,
                t_hash,
                t_prefix,
                now_iso,
            ),
        )
        row = conn.execute(
            "SELECT * FROM connections WHERE connection_id = ?", (conn_id,)
        ).fetchone()
        conn_out = _fetch_connection_out(conn, row)

    base_url = str(request.base_url).rstrip("/")
    if "testserver" in base_url:
        base_url = "http://localhost:8000"

    return ConnectionCreateResponse(
        connection=conn_out,
        ingestion_token=raw_token,
        otlp_http_endpoint=f"{base_url}/api/otlp/v1/traces",
        otlp_grpc_endpoint="localhost:4317 (OTLP gRPC via Collector -> HTTP bridge)",
    )


@router.get("/connections", response_model=List[ConnectionOut])
def list_connections() -> List[ConnectionOut]:
    """List all configured infrastructure connections without exposing secret tokens."""
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM connections ORDER BY created_at DESC"
        ).fetchall()
        return [_fetch_connection_out(conn, r) for r in rows]


@router.get("/connections/{connection_id}", response_model=ConnectionOut)
def get_connection_detail(connection_id: str) -> ConnectionOut:
    """Get details for a specific connection."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM connections WHERE connection_id = ?", (connection_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Connection '{connection_id}' not found")
        return _fetch_connection_out(conn, row)


@router.post("/connections/{connection_id}/verify", response_model=ConnectionVerifyResponse)
def verify_connection(connection_id: str) -> ConnectionVerifyResponse:
    """Verify whether authenticated telemetry has actually arrived for this connection."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM connections WHERE connection_id = ?", (connection_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Connection '{connection_id}' not found")

        svcs = [
            r["service_name"]
            for r in conn.execute(
                "SELECT service_name FROM connection_services WHERE connection_id = ? ORDER BY service_name ASC",
                (connection_id,),
            ).fetchall()
        ]
        dep_cnt = conn.execute(
            "SELECT COUNT(*) AS c FROM connection_dependencies WHERE connection_id = ?",
            (connection_id,),
        ).fetchone()["c"]

    spans_rx = int(row["spans_received"] or 0)
    traces_rx = int(row["traces_received"] or 0)
    auth_fails = int(row["auth_failures"] or 0)
    status = row["status"]

    if status == "revoked":
        v_state = "authentication_failed"
        msg = "Credentials have been revoked. Generate a new connection to resume ingestion."
    elif auth_fails > 0 and spans_rx == 0:
        v_state = "authentication_failed"
        msg = "Authentication failed on recent OTLP requests. Verify Bearer token."
    elif spans_rx == 0:
        v_state = "waiting_for_telemetry"
        msg = "Waiting for authenticated OTLP telemetry. No spans received yet."
    elif status == "incomplete_traces":
        v_state = "telemetry_received"
        msg = f"Received {spans_rx} span(s) across {traces_rx} trace(s), but some traces are incomplete."
    else:
        v_state = "connection_verified"
        msg = f"Connection verified! Received {spans_rx} span(s) across {traces_rx} trace(s) from {len(svcs)} service(s)."

    return ConnectionVerifyResponse(
        connection_id=connection_id,
        status=status,
        verification_state=v_state,
        message=msg,
        services_discovered=len(svcs),
        dependencies_discovered=int(dep_cnt),
        traces_received=traces_rx,
        spans_received=spans_rx,
        last_telemetry_at=row["last_telemetry_at"],
        detected_services=svcs,
    )


@router.post("/connections/{connection_id}/revoke", response_model=ConnectionOut)
def revoke_connection(connection_id: str) -> ConnectionOut:
    """Revoke credentials for a connection."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM connections WHERE connection_id = ?", (connection_id,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail=f"Connection '{connection_id}' not found")
        conn.execute(
            "UPDATE connections SET status = 'revoked', revoked_at = ? WHERE connection_id = ?",
            (now_iso, connection_id),
        )
        updated = conn.execute(
            "SELECT * FROM connections WHERE connection_id = ?", (connection_id,)
        ).fetchone()
        return _fetch_connection_out(conn, updated)


@router.get("/connections/{connection_id}/services", response_model=List[ConnectionServiceOut])
def get_connection_services(connection_id: str) -> List[ConnectionServiceOut]:
    """List services automatically discovered from a connection's OTLP spans."""
    with db_session() as conn:
        exists = conn.execute(
            "SELECT 1 FROM connections WHERE connection_id = ?", (connection_id,)
        ).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail=f"Connection '{connection_id}' not found")
        rows = conn.execute(
            """
            SELECT service_name, environment, span_count, last_seen
            FROM connection_services
            WHERE connection_id = ?
            ORDER BY last_seen DESC
            """,
            (connection_id,),
        ).fetchall()
    return [
        ConnectionServiceOut(
            service_name=r["service_name"],
            environment=r["environment"],
            span_count=r["span_count"],
            last_seen=r["last_seen"],
        )
        for r in rows
    ]


@router.get("/telemetry/status", response_model=TelemetryStatusResponse)
def get_telemetry_status() -> TelemetryStatusResponse:
    """Return overall OTLP connection & discovery status."""
    with db_session() as conn:
        active_conns = conn.execute(
            "SELECT COUNT(*) AS c FROM connections WHERE status IN ('connected', 'incomplete_traces')"
        ).fetchone()["c"]
        total_conns = conn.execute("SELECT COUNT(*) AS c FROM connections").fetchone()["c"]
        svc_cnt = conn.execute("SELECT COUNT(*) AS c FROM services").fetchone()["c"]
        dep_cnt = conn.execute("SELECT COUNT(*) AS c FROM service_dependencies").fetchone()["c"]
        trace_cnt = conn.execute("SELECT COUNT(*) AS c FROM traces").fetchone()["c"]
        last_row = conn.execute(
            "SELECT MAX(last_telemetry_at) AS last_ts FROM connections"
        ).fetchone()

    if active_conns > 0:
        conn_status = "connected"
    elif total_conns > 0:
        conn_status = "waiting_for_telemetry"
    else:
        conn_status = "disconnected"

    return TelemetryStatusResponse(
        connection_status=conn_status,
        active_connections=int(active_conns),
        discovered_services=int(svc_cnt),
        discovered_dependencies=int(dep_cnt),
        total_traces_received=int(trace_cnt),
        last_telemetry_received=last_row["last_ts"] if last_row else None,
    )


@router.get("/telemetry/recent", response_model=List[RecentTelemetryItem])
def get_recent_telemetry(limit: int = 20) -> List[RecentTelemetryItem]:
    """Return recent traces received by NexRoot."""
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT trace_id, root_service, root_operation, span_count,
                   duration_ms, status, is_complete, telemetry_source, created_at
            FROM traces
            ORDER BY start_time_ns DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [
        RecentTelemetryItem(
            trace_id=r["trace_id"],
            root_service=r["root_service"],
            root_operation=r["root_operation"],
            span_count=r["span_count"],
            duration_ms=r["duration_ms"],
            status=r["status"],
            is_complete=bool(r["is_complete"]),
            telemetry_source=r["telemetry_source"],
            created_at=r["created_at"],
        )
        for r in rows
    ]


@router.post("/otlp/v1/traces")
def receive_otlp_traces_api(
    payload: Dict[str, Any],
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    """OTLP/HTTP JSON trace ingestion endpoint (/api/otlp/v1/traces)."""
    conn_info, ingest_res = process_otlp_payload(payload, authorization)
    return {
        "status": "accepted",
        "connection_id": conn_info["connection_id"],
        "ingested_traces": ingest_res.ingested_traces,
        "ingested_spans": ingest_res.ingested_spans,
    }


@otlp_root_router.post("/v1/traces")
def receive_otlp_traces_root(
    payload: Dict[str, Any],
    authorization: Optional[str] = Header(default=None),
) -> Dict[str, Any]:
    """Standard OTLP/HTTP JSON endpoint (/v1/traces) for OTel SDK & Collector exporters."""
    conn_info, ingest_res = process_otlp_payload(payload, authorization)
    return {
        "status": "accepted",
        "connection_id": conn_info["connection_id"],
        "ingested_traces": ingest_res.ingested_traces,
        "ingested_spans": ingest_res.ingested_spans,
    }
