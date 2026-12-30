from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.core.auth import AuthContext, OrgContext, get_current_user, get_org_context
from app.core.config import settings
from app.database.init_db import init_db
from app.main import app


@pytest.mark.no_auth_override
def test_unauthorized_requests_rejected(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "unauth_test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))

    with TestClient(app) as client:
        for path in ["/api/overview", "/api/services", "/api/traces", "/api/connections", "/api/team/members"]:
            res = client.get(path)
            assert res.status_code == 401


@pytest.mark.no_auth_override
def test_rbac_role_permissions_enforced(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "rbac_test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))

    def _set_role(role: str, assigned=None):
        user = AuthContext(uid="u1", email="u@org.test", full_name="User", email_verified=True)
        org = OrgContext(
            user=user,
            organization_id="ORG-1001",
            organization_name="ShopSphere",
            role=role,  # type: ignore
            assigned_service_ids=assigned or [],
        )
        app.dependency_overrides[get_current_user] = lambda: user
        app.dependency_overrides[get_org_context] = lambda: org

    with TestClient(app) as client:
        # Viewer cannot access raw traces or simulations
        _set_role("viewer")
        assert client.get("/api/overview").status_code == 200
        assert client.get("/api/traces").status_code == 403
        assert client.post("/api/traces/synthetic", json={"count": 1}).status_code == 403
        assert client.get("/api/audit-logs").status_code == 403

        # Engineer can run simulations, cannot manage subscription
        _set_role("engineer")
        assert client.post("/api/traces/synthetic", json={"count": 1}).status_code == 200
        assert client.get("/api/subscription").status_code == 403

        # Developer only sees assigned services
        _set_role("developer", assigned=["order-service", "payment-service"])
        svcs = client.get("/api/services").json()
        assert {s["name"] for s in svcs}.issubset({"order-service", "payment-service"})
        assert client.post("/api/connections", json={"connection_name": "x", "environment": "prod"}).status_code == 403

    app.dependency_overrides.clear()


@pytest.mark.no_auth_override
def test_cross_organization_data_isolation(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "isolation_test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))

    def _use_org(org_id: str, org_name: str):
        user = AuthContext(uid=f"admin-{org_id}", email=f"a@{org_id}.test", full_name="Admin", email_verified=True)
        org = OrgContext(
            user=user,
            organization_id=org_id,
            organization_name=org_name,
            role="admin",
            assigned_service_ids=[],
        )
        app.dependency_overrides[get_current_user] = lambda: user
        app.dependency_overrides[get_org_context] = lambda: org

    with TestClient(app) as client:
        # Inject fault in ORG-1001 (ShopSphere)
        _use_org("ORG-1001", "ShopSphere")
        fi_res = client.post(
            "/api/fault-injection/start",
            json={
                "target_service": "database-service",
                "fault_type": "high_latency",
                "fault_intensity": 900.0,
                "duration_seconds": 60,
                "scenario_name": "ShopSphere DB Fault",
            },
        )
        assert fi_res.status_code == 200
        assert client.get("/api/overview").json()["total_services"] == 7
        assert client.get("/api/overview").json()["active_incidents"] >= 1

        # Verify ORG-1002 (FinStack) remains completely empty and unaffected
        _use_org("ORG-1002", "FinStack")
        ov_fin = client.get("/api/overview").json()
        assert ov_fin["total_services"] == 0
        assert ov_fin["active_incidents"] == 0
        assert client.get("/api/topology").json()["nodes"] == []
        assert client.get("/api/incidents").json() == []

    app.dependency_overrides.clear()
