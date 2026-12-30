from pathlib import Path
from fastapi.testclient import TestClient

from app.anomaly.detector import update_historical_baselines
from app.core.config import settings
from app.database.init_db import init_db
from app.main import app
from app.root_cause.pipeline import run_root_cause_pipeline
from app.schemas.trace import SpanIn
from app.telemetry.processor import ingest_spans


def _seed_history(db_file: Path, count: int = 12) -> None:
    ms = 1_000_000
    base_ns = 1_700_000_000_000_000_000
    spans = []
    for i in range(count):
        t0 = base_ns + i * 1_000_000_000
        spans.extend(
            [
                SpanIn(
                    trace_id=f"T-rc-base-{i}",
                    span_id=f"ord-{i}",
                    parent_span_id=None,
                    service_name="order-service",
                    operation_name="CreateOrder",
                    start_time_ns=t0,
                    end_time_ns=t0 + 140 * ms,  # 50ms local, 90ms wait
                ),
                SpanIn(
                    trace_id=f"T-rc-base-{i}",
                    span_id=f"pay-{i}",
                    parent_span_id=f"ord-{i}",
                    service_name="payment-service",
                    operation_name="Charge",
                    start_time_ns=t0 + 25 * ms,
                    end_time_ns=t0 + 115 * ms,  # 40ms local, 50ms wait
                ),
                SpanIn(
                    trace_id=f"T-rc-base-{i}",
                    span_id=f"db-{i}",
                    parent_span_id=f"pay-{i}",
                    service_name="database-service",
                    operation_name="SELECT",
                    start_time_ns=t0 + 45 * ms,
                    end_time_ns=t0 + 95 * ms,  # 50ms local, 0ms wait
                ),
            ]
        )
    ingest_spans(spans, telemetry_source="synthetic", db_path=str(db_file))
    update_historical_baselines(db_path=str(db_file))


def test_database_bottleneck_ranks_first_and_generates_summary(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "rc_db_bottleneck.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))
    _seed_history(db_file)

    # Normal system -> no incident
    assert run_root_cause_pipeline(min_samples=10, db_path=str(db_file)) is None

    # Database bottleneck: DB=800ms local, Payment=50ms local, Order=50ms local
    ms = 1_000_000
    t0 = 1_700_000_050_000_000_000
    ingest_spans(
        [
            SpanIn(
                trace_id="T-db-inc",
                span_id="ord-inc",
                parent_span_id=None,
                service_name="order-service",
                operation_name="CreateOrder",
                start_time_ns=t0,
                end_time_ns=t0 + 900 * ms,
            ),
            SpanIn(
                trace_id="T-db-inc",
                span_id="pay-inc",
                parent_span_id="ord-inc",
                service_name="payment-service",
                operation_name="Charge",
                start_time_ns=t0 + 25 * ms,
                end_time_ns=t0 + 875 * ms,
            ),
            SpanIn(
                trace_id="T-db-inc",
                span_id="db-inc",
                parent_span_id="pay-inc",
                service_name="database-service",
                operation_name="SELECT",
                start_time_ns=t0 + 50 * ms,
                end_time_ns=t0 + 850 * ms,  # 800ms local
            ),
        ],
        telemetry_source="synthetic",
        db_path=str(db_file),
    )

    with TestClient(app) as client:
        res = client.post("/api/incidents/analyze")
        assert res.status_code == 200
        analysis = res.json()
        assert analysis is not None
        assert analysis["incident"]["primary_root_cause"] == "database-service"
        assert analysis["incident"]["is_inconclusive"] is False
        assert analysis["candidates"][0]["service_name"] == "database-service"
        assert analysis["candidates"][0]["rank"] == 1
        assert "database-service" in analysis["investigation_summary"]
        assert "800.0 ms" in analysis["investigation_summary"]

        inc_id = analysis["incident"]["incident_id"]
        assert len(client.get("/api/incidents").json()) == 1
        assert client.get(f"/api/incidents/{inc_id}/analysis").status_code == 200
        timeline = client.get(f"/api/incidents/{inc_id}/timeline").json()
        assert len(timeline) >= 1
        assert timeline[0]["is_earliest"] is True


def test_payment_bottleneck_ranks_payment_first(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "rc_pay_bottleneck.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))
    _seed_history(db_file)

    # Payment bottleneck: Payment=850ms local, DB=50ms local, Order=50ms local
    ms = 1_000_000
    t0 = 1_700_000_060_000_000_000
    ingest_spans(
        [
            SpanIn(
                trace_id="T-pay-inc",
                span_id="ord-p",
                parent_span_id=None,
                service_name="order-service",
                operation_name="CreateOrder",
                start_time_ns=t0,
                end_time_ns=t0 + 950 * ms,
            ),
            SpanIn(
                trace_id="T-pay-inc",
                span_id="pay-p",
                parent_span_id="ord-p",
                service_name="payment-service",
                operation_name="Charge",
                start_time_ns=t0 + 25 * ms,
                end_time_ns=t0 + 925 * ms,  # 900ms total, 50ms db wait => 850ms local
            ),
            SpanIn(
                trace_id="T-pay-inc",
                span_id="db-p",
                parent_span_id="pay-p",
                service_name="database-service",
                operation_name="SELECT",
                start_time_ns=t0 + 800 * ms,
                end_time_ns=t0 + 850 * ms,  # 50ms local
            ),
        ],
        telemetry_source="synthetic",
        db_path=str(db_file),
    )

    analysis = run_root_cause_pipeline(min_samples=10, db_path=str(db_file))
    assert analysis is not None
    assert analysis.incident.primary_root_cause == "payment-service"
    assert analysis.candidates[0].service_name == "payment-service"
