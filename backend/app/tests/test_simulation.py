from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.database.init_db import init_db
from app.main import app


def test_fault_injection_start_detect_stop_reset(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "phase8_test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))

    with TestClient(app) as client:
        # Inject High Latency into database-service
        res = client.post(
            "/api/fault-injection/start",
            json={
                "target_service": "database-service",
                "fault_type": "high_latency",
                "fault_intensity": 900.0,
                "duration_seconds": 60,
                "scenario_name": "DB Latency Test",
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["active_scenario"]["status"] == "active"
        assert data["active_scenario"]["detected_root_cause"] == "database-service"
        assert data["active_scenario"]["detection_matched"] is True
        assert data["latest_analysis"]["incident"]["primary_root_cause"] == "database-service"

        # Stop fault
        stop_res = client.post("/api/fault-injection/stop")
        assert stop_res.status_code == 200
        assert stop_res.json()["active_scenario"] is None

        # Reset fault -> all services healthy
        reset_res = client.post("/api/fault-injection/reset")
        assert reset_res.status_code == 200
        svcs = client.get("/api/services").json()
        assert all(s["health_status"] == "healthy" for s in svcs)


def test_incident_replay_scenarios(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "phase9_test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))

    with TestClient(app) as client:
        # Scenario A: Database Bottleneck
        res_a = client.post(
            "/api/incidents/replay",
            json={
                "scenario_name": "Scenario A: Database Bottleneck",
                "service_latencies": {
                    "database-service": 900.0,
                    "payment-service": 40.0,
                    "order-service": 50.0,
                },
            },
        )
        assert res_a.status_code == 200
        assert res_a.json()["analysis"]["incident"]["primary_root_cause"] == "database-service"

        # Scenario B: Payment Bottleneck
        res_b = client.post(
            "/api/incidents/replay",
            json={
                "scenario_name": "Scenario B: Payment Bottleneck",
                "service_latencies": {
                    "database-service": 45.0,
                    "payment-service": 900.0,
                    "order-service": 50.0,
                },
            },
        )
        assert res_b.status_code == 200
        assert res_b.json()["analysis"]["incident"]["primary_root_cause"] == "payment-service"

        # Reset
        res_reset = client.post(
            "/api/incidents/replay",
            json={"scenario_name": "Reset", "reset": True},
        )
        assert res_reset.status_code == 200
        assert res_reset.json()["analysis"] is None
