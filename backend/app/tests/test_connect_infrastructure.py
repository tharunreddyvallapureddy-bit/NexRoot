from pathlib import Path
from fastapi.testclient import TestClient

from app.core.config import settings
from app.database.init_db import init_db
from app.main import app


def test_connect_infrastructure_otlp_discovery_and_security(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "connect_infra_test.db"
    monkeypatch.setattr(settings, "db_path", str(db_file))
    init_db(str(db_file))

    with TestClient(app) as client:
        # 1. Verify topology is empty initially (no hardcoded dependencies)
        topo_empty = client.get("/api/topology").json()
        assert topo_empty["nodes"] == []
        assert topo_empty["edges"] == []

        # 2. Create connection
        create_res = client.post(
            "/api/connections",
            json={
                "connection_name": "prod-collector",
                "environment": "production",
                "connection_method": "collector",
            },
        )
        assert create_res.status_code == 200
        created = create_res.json()
        conn_id = created["connection"]["connection_id"]
        token = created["ingestion_token"]
        assert token.startswith("nr_live_")

        # Secret token must NOT be exposed in GET /api/connections
        list_res = client.get("/api/connections").json()
        assert len(list_res) == 1
        assert "ingestion_token" not in list_res[0]
        assert token not in str(list_res[0])

        # 3. Verify before telemetry -> must remain waiting_for_telemetry
        verify_before = client.post(f"/api/connections/{conn_id}/verify").json()
        assert verify_before["verification_state"] == "waiting_for_telemetry"
        assert verify_before["spans_received"] == 0

        # 4. Unauthenticated OTLP push -> 401
        now_ns = 1_700_000_000_000_000_000
        ms = 1_000_000
        otlp_payload = {
            "resourceSpans": [
                {
                    "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "order-service"}}]},
                    "scopeSpans": [
                        {
                            "spans": [
                                {
                                    "traceId": "trace-otlp-1",
                                    "spanId": "sp-ord",
                                    "name": "POST /orders",
                                    "startTimeUnixNano": now_ns,
                                    "endTimeUnixNano": now_ns + 300 * ms,
                                    "status": {"code": 1},
                                }
                            ]
                        }
                    ],
                },
                {
                    "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "payment-service"}}]},
                    "scopeSpans": [
                        {
                            "spans": [
                                {
                                    "traceId": "trace-otlp-1",
                                    "spanId": "sp-pay",
                                    "parentSpanId": "sp-ord",
                                    "name": "ChargeCard",
                                    "startTimeUnixNano": now_ns + 20 * ms,
                                    "endTimeUnixNano": now_ns + 260 * ms,
                                    "status": {"code": 1},
                                }
                            ]
                        }
                    ],
                },
                {
                    "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "database-service"}}]},
                    "scopeSpans": [
                        {
                            "spans": [
                                {
                                    "traceId": "trace-otlp-1",
                                    "spanId": "sp-db",
                                    "parentSpanId": "sp-pay",
                                    "name": "INSERT payments",
                                    "startTimeUnixNano": now_ns + 40 * ms,
                                    "endTimeUnixNano": now_ns + 240 * ms,
                                    "status": {"code": 1},
                                }
                            ]
                        }
                    ],
                },
                {
                    "resource": {"attributes": [{"key": "service.name", "value": {"stringValue": "inventory-service"}}]},
                    "scopeSpans": [
                        {
                            "spans": [
                                {
                                    "traceId": "trace-otlp-1",
                                    "spanId": "sp-inv",
                                    "parentSpanId": "sp-ord",
                                    "name": "ReserveStock",
                                    "startTimeUnixNano": now_ns + 10 * ms,
                                    "endTimeUnixNano": now_ns + 80 * ms,
                                    "status": {"code": 1},
                                }
                            ]
                        }
                    ],
                },
            ]
        }

        unauth_res = client.post("/api/otlp/v1/traces", json=otlp_payload)
        assert unauth_res.status_code == 401

        # 5. Authenticated OTLP push -> accepted & services/dependencies discovered
        auth_res = client.post(
            "/api/otlp/v1/traces",
            json=otlp_payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert auth_res.status_code == 200
        assert auth_res.json()["ingested_spans"] == 4

        # Duplicate export -> deduplicated
        dup_res = client.post(
            "/api/otlp/v1/traces",
            json=otlp_payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert dup_res.status_code == 200
        assert dup_res.json()["ingested_spans"] == 0

        # 6. Verify connection -> connection_verified
        verify_after = client.post(f"/api/connections/{conn_id}/verify").json()
        assert verify_after["verification_state"] == "connection_verified"
        assert verify_after["services_discovered"] == 4
        assert verify_after["dependencies_discovered"] == 3
        assert set(verify_after["detected_services"]) == {
            "order-service",
            "payment-service",
            "database-service",
            "inventory-service",
        }

        # 7. NetworkX /api/topology reflects the exact discovered edges
        topo = client.get("/api/topology").json()
        edges = {(e["source"], e["target"]) for e in topo["edges"]}
        assert edges == {
            ("order-service", "payment-service"),
            ("payment-service", "database-service"),
            ("order-service", "inventory-service"),
        }

        # 8. Revoke credentials -> subsequent OTLP push rejected
        rev_res = client.post(f"/api/connections/{conn_id}/revoke")
        assert rev_res.status_code == 200
        assert rev_res.json()["status"] == "revoked"

        after_revoke = client.post(
            "/api/otlp/v1/traces",
            json=otlp_payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert after_revoke.status_code == 401
