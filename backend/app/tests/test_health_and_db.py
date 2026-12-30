from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.database.init_db import init_db, list_tables
from app.main import app


EXPECTED_TABLES = {
    "anomalies",
    "fault_injection_scenarios",
    "historical_baselines",
    "incidents",
    "root_cause_results",
    "service_dependencies",
    "service_metrics",
    "services",
    "spans",
    "traces",
}


def test_sqlite_schema_creation(tmp_path: Path) -> None:
    db_file = tmp_path / "test_nexroot.db"
    init_db(str(db_file))
    tables = set(list_tables(str(db_file)))
    assert EXPECTED_TABLES.issubset(tables)


def test_health_endpoint(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "api_test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))

    with TestClient(app) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["app_name"] == "NexRoot"
        assert data["database_connected"] is True
        assert EXPECTED_TABLES.issubset(set(data["tables"]))
