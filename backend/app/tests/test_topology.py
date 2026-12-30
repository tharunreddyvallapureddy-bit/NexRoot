from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.database.init_db import init_db
from app.graph.dependency_graph import (
    build_dependency_graph,
    get_callers,
    get_dependencies,
    get_dependency_paths,
)
from app.main import app


def test_networkx_graph_and_monitoring_endpoints(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "phase4_test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))

    with TestClient(app) as client:
        # Generate synthetic traces to populate services and dependencies
        res = client.post("/api/traces/synthetic", json={"count": 3, "include_error_trace": False})
        assert res.status_code == 200

        # Check NetworkX graph directly
        graph = build_dependency_graph(db_path=str(db_file))
        assert "api-gateway" in graph
        assert "database-service" in graph
        assert graph.has_edge("order-service", "payment-service")
        assert graph.has_edge("payment-service", "database-service")
        assert not graph.has_edge("api-gateway", "database-service")

        callers = get_callers(graph, "database-service")
        assert set(callers) == {
            "api-gateway",
            "order-service",
            "payment-service",
            "inventory-service",
        }

        deps = get_dependencies(graph, "payment-service")
        assert deps == ["database-service"]

        paths = get_dependency_paths(graph, "api-gateway", "database-service")
        assert ["api-gateway", "order-service", "payment-service", "database-service"] in paths

        # Check REST endpoints
        topo = client.get("/api/topology").json()
        assert len(topo["nodes"]) == 7
        assert len(topo["edges"]) >= 6

        svcs = client.get("/api/services").json()
        assert len(svcs) == 7

        overview = client.get("/api/overview").json()
        assert overview["total_services"] == 7
        assert overview["healthy_services"] == 7

        metrics = client.get("/api/metrics?service_name=database-service").json()
        assert len(metrics["metrics"]) == 3
