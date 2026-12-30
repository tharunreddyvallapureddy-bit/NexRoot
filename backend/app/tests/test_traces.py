from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.database.db import db_session
from app.database.init_db import init_db
from app.main import app


def _setup_test_db(tmp_path: Path, monkeypatch) -> Path:
    db_file = tmp_path / "phase2_test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))
    return db_file


def test_ingest_valid_trace_and_extract_dependencies(tmp_path: Path, monkeypatch) -> None:
    db_file = _setup_test_db(tmp_path, monkeypatch)
    base = 1_700_000_000_000_000_000

    payload = {
        "telemetry_source": "real",
        "spans": [
            {
                "trace_id": "T100",
                "span_id": "sp-order",
                "parent_span_id": None,
                "service_name": "order-service",
                "operation_name": "CreateOrder",
                "start_time_ns": base,
                "end_time_ns": base + 1_000_000_000,
                "status": "ok",
            },
            {
                "trace_id": "T100",
                "span_id": "sp-payment",
                "parent_span_id": "sp-order",
                "service_name": "payment-service",
                "operation_name": "Charge",
                "start_time_ns": base + 50_000_000,
                "end_time_ns": base + 950_000_000,
                "status": "ok",
            },
            {
                "trace_id": "T100",
                "span_id": "sp-db",
                "parent_span_id": "sp-payment",
                "service_name": "database-service",
                "operation_name": "SELECT",
                "start_time_ns": base + 100_000_000,
                "end_time_ns": base + 900_000_000,
                "status": "ok",
            },
        ],
    }

    with TestClient(app) as client:
        res = client.post("/api/traces/ingest", json=payload)
        assert res.status_code == 200
        body = res.json()
        assert body["ingested_traces"] == 1
        assert body["ingested_spans"] == 3
        assert body["telemetry_source"] == "real"
        t = body["traces"][0]
        assert t["trace_id"] == "T100"
        assert t["is_complete"] is True
        assert t["completeness_score"] == 1.0
        assert t["duration_ms"] == 1000.0

        # Verify GET /api/traces/{trace_id}
        detail_res = client.get("/api/traces/T100")
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert len(detail["spans"]) == 3
        assert detail["root_service"] == "order-service"

    # Verify dependencies: order->payment and payment->database ONLY (not order->database)
    with db_session(str(db_file)) as conn:
        deps = conn.execute(
            "SELECT source_service, target_service FROM service_dependencies"
        ).fetchall()
        edges = {(r["source_service"], r["target_service"]) for r in deps}
        assert edges == {
            ("order-service", "payment-service"),
            ("payment-service", "database-service"),
        }


def test_incomplete_trace_detection(tmp_path: Path, monkeypatch) -> None:
    _setup_test_db(tmp_path, monkeypatch)
    base = 1_700_000_000_000_000_000

    payload = {
        "telemetry_source": "real",
        "spans": [
            {
                "trace_id": "T101",
                "span_id": "sp-payment",
                "parent_span_id": "sp-missing-order",
                "service_name": "payment-service",
                "operation_name": "Charge",
                "start_time_ns": base + 50_000_000,
                "end_time_ns": base + 500_000_000,
                "status": "error",
                "error_message": "Timeout waiting for DB",
                "attributes": {"expected_downstream": "database-service"},
            }
        ],
    }

    with TestClient(app) as client:
        res = client.post("/api/traces/ingest", json=payload)
        assert res.status_code == 200
        t = res.json()["traces"][0]
        assert t["is_complete"] is False
        assert t["completeness_score"] < 1.0
        notes_joined = " ".join(t["missing_span_notes"])
        assert "sp-missing-order" in notes_joined
        assert "database-service" in notes_joined

        # Filter incomplete traces via GET /api/traces?is_complete=false
        list_res = client.get("/api/traces?is_complete=false")
        assert list_res.status_code == 200
        assert len(list_res.json()) == 1
        assert list_res.json()[0]["trace_id"] == "T101"


def test_synthetic_telemetry_generation_and_isolation(tmp_path: Path, monkeypatch) -> None:
    _setup_test_db(tmp_path, monkeypatch)

    with TestClient(app) as client:
        res = client.post(
            "/api/traces/synthetic",
            json={"count": 3, "include_error_trace": True},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["ingested_traces"] == 3
        assert body["telemetry_source"] == "synthetic"

        synth_traces = client.get("/api/traces?telemetry_source=synthetic").json()
        real_traces = client.get("/api/traces?telemetry_source=real").json()
        assert len(synth_traces) == 3
        assert len(real_traces) == 0
        assert any(t["status"] == "error" for t in synth_traces)
