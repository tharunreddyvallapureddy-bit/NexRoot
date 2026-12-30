from datetime import datetime, timezone

from app.database.db import db_session
from app.database.init_db import init_db
from app.schemas.trace import SpanIn
from app.telemetry.live_tracker import process_live_telemetry_update
from app.telemetry.processor import ingest_spans


def _make_chain_spans(
    trace_id: str,
    db_local_ms: float,
    pay_local_ms: float,
    ord_local_ms: float,
    base_ns: int,
):
    """Create a 3-service chain: order-service -> payment-service -> database-service."""
    ord_start = base_ns
    pay_start = ord_start + int(ord_local_ms * 1_000_000)
    db_start = pay_start + int(pay_local_ms * 1_000_000)
    db_end = db_start + int(db_local_ms * 1_000_000)
    pay_end = db_end + 1_000_000
    ord_end = pay_end + 1_000_000

    return [
        SpanIn(
            trace_id=trace_id,
            span_id=f"{trace_id}-ord",
            parent_span_id=None,
            service_name="order-service",
            operation_name="POST /orders",
            start_time_ns=ord_start,
            end_time_ns=ord_end,
            status="ok",
        ),
        SpanIn(
            trace_id=trace_id,
            span_id=f"{trace_id}-pay",
            parent_span_id=f"{trace_id}-ord",
            service_name="payment-service",
            operation_name="POST /payments",
            start_time_ns=pay_start,
            end_time_ns=pay_end,
            status="ok",
        ),
        SpanIn(
            trace_id=trace_id,
            span_id=f"{trace_id}-db",
            parent_span_id=f"{trace_id}-pay",
            service_name="database-service",
            operation_name="SELECT orders",
            start_time_ns=db_start,
            end_time_ns=db_end,
            status="ok",
        ),
    ]


def test_live_tracker_auto_detects_and_auto_resolves(tmp_path):
    db_file = str(tmp_path / "live_test.db")
    init_db(db_file)
    org_id = "ORG-LIVE-TEST"
    base_ns = int(datetime.now(timezone.utc).timestamp() * 1_000_000_000)

    # 1. Seed 10 healthy baseline traces
    for i in range(10):
        spans = _make_chain_spans(
            f"t-ok-{i}",
            db_local_ms=30.0,
            pay_local_ms=25.0,
            ord_local_ms=20.0,
            base_ns=base_ns + i * 1_000_000_000,
        )
        res = ingest_spans(spans, telemetry_source="real", organization_id=org_id, db_path=db_file)
        out = process_live_telemetry_update(
            organization_id=org_id,
            telemetry_source="real",
            ingested_traces=res.ingested_traces,
            ingested_spans=res.ingested_spans,
            db_path=db_file,
        )
        assert out["incident_id"] is None

    # 2. Inject a severe database-service latency spike (1200ms vs ~30ms baseline)
    spike_spans = _make_chain_spans(
        "t-spike-1",
        db_local_ms=1200.0,
        pay_local_ms=25.0,
        ord_local_ms=20.0,
        base_ns=base_ns + 20 * 1_000_000_000,
    )
    res = ingest_spans(spike_spans, telemetry_source="real", organization_id=org_id, db_path=db_file)
    out = process_live_telemetry_update(
        organization_id=org_id,
        telemetry_source="real",
        ingested_traces=res.ingested_traces,
        ingested_spans=res.ingested_spans,
        db_path=db_file,
    )
    assert out["anomalies_count"] > 0
    assert out["incident_id"] is not None

    with db_session(db_file) as conn:
        inc = conn.execute(
            "SELECT status, primary_root_cause FROM incidents WHERE incident_id = ?",
            (out["incident_id"],),
        ).fetchone()
        assert inc["status"] == "open"
        assert inc["primary_root_cause"] == "database-service"

    # 3. Recovery: send healthy trace -> should auto-resolve the open incident
    rec_spans = _make_chain_spans(
        "t-rec-1",
        db_local_ms=30.0,
        pay_local_ms=25.0,
        ord_local_ms=20.0,
        base_ns=base_ns + 30 * 1_000_000_000,
    )
    res = ingest_spans(rec_spans, telemetry_source="real", organization_id=org_id, db_path=db_file)
    out_rec = process_live_telemetry_update(
        organization_id=org_id,
        telemetry_source="real",
        ingested_traces=res.ingested_traces,
        ingested_spans=res.ingested_spans,
        db_path=db_file,
    )
    assert out_rec["anomalies_count"] == 0
    assert out_rec["resolved_count"] >= 1

    with db_session(db_file) as conn:
        inc = conn.execute(
            "SELECT status, resolved_at FROM incidents WHERE incident_id = ?",
            (out["incident_id"],),
        ).fetchone()
        assert inc["status"] == "resolved"
        assert inc["resolved_at"] is not None
