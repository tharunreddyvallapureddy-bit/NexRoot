from pathlib import Path
from fastapi.testclient import TestClient

from app.anomaly.detector import update_historical_baselines
from app.core.config import settings
from app.database.init_db import init_db
from app.main import app
from app.schemas.trace import SpanIn
from app.telemetry.processor import ingest_spans


def test_incomplete_trace_and_multi_anomaly_scenarios(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "phase12_e2e.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))

    with TestClient(app) as client:
        # 1. Seed 12 healthy synthetic traces and compute baselines
        assert client.post("/api/traces/synthetic", json={"count": 12}).status_code == 200
        update_historical_baselines(db_path=str(db_file))

        # 2. Normal system -> analyze returns null (no incident)
        res_norm = client.post("/api/incidents/analyze")
        assert res_norm.status_code == 200
        assert res_norm.json() is None

        # 3. Incomplete trace scenario (Scenario 4)
        ms = 1_000_000
        t0 = 1_800_000_000_000_000_000
        ingest_spans(
            [
                SpanIn(
                    trace_id="T-e2e-inc",
                    span_id="sp-pay-only",
                    parent_span_id="sp-missing-order",
                    service_name="payment-service",
                    operation_name="ChargeCard",
                    start_time_ns=t0,
                    end_time_ns=t0 + 400 * ms,
                    status="error",
                    error_message="DB timeout",
                    attributes={"expected_downstream": "database-service"},
                )
            ],
            telemetry_source="real",
            db_path=str(db_file),
        )
        res_inc = client.post("/api/incidents/analyze?telemetry_source=real")
        assert res_inc.status_code == 200
        inc_data = res_inc.json()
        assert inc_data is not None
        assert inc_data["incident"]["trace_completeness_score"] < 1.0
        assert len(inc_data["incomplete_trace_warnings"]) >= 1

        # 4. Multiple simultaneous anomalies (Scenario 5)
        res_multi = client.post(
            "/api/incidents/replay",
            json={
                "scenario_name": "Multi-Service Degradation",
                "service_latencies": {
                    "database-service": 850.0,
                    "payment-service": 400.0,
                    "order-service": 60.0,
                },
                "error_services": ["database-service"],
            },
        )
        assert res_multi.status_code == 200
        multi_analysis = res_multi.json()["analysis"]
        assert len(multi_analysis["candidates"]) >= 2
        assert multi_analysis["candidates"][0]["service_name"] == "database-service"
