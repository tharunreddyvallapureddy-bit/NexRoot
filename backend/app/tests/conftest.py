import pytest
from app.core.auth import AuthContext, OrgContext, get_current_user, get_org_context
from app.core.config import settings
from app.main import app


@pytest.fixture(autouse=True)
def default_auth_override(request, monkeypatch):
    """Provide a default Admin OrgContext and demo mode for unit tests unless marked `no_auth_override`."""
    monkeypatch.setattr(settings, "mode", "demo")
    if request.node.get_closest_marker("no_auth_override"):
        app.dependency_overrides.clear()
        yield
        app.dependency_overrides.clear()
        return

    mock_user = AuthContext(
        uid="test-admin-uid",
        email="admin@nexroot.test",
        full_name="Test Admin",
        email_verified=True,
    )
    mock_org = OrgContext(
        user=mock_user,
        organization_id="DEFAULT",
        organization_name="Default Test Org",
        role="admin",
        assigned_service_ids=[],
    )
    app.dependency_overrides[get_current_user] = lambda: mock_user
    app.dependency_overrides[get_org_context] = lambda: mock_org
    yield
    app.dependency_overrides.clear()
