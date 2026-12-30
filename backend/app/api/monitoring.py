import json
from typing import List, Optional
from fastapi import APIRouter, Query

from app.database.db import db_session
from app.graph.dependency_graph import build_dependency_graph, get_topology_data
from app.schemas.topology import (
    BaselineSummary,
    MetricsResponse,
    OverviewIncidentItem,
    OverviewResponse,
    ServiceMetricPoint,
    ServiceOut,
    TopologyResponse,
)

router = APIRouter(tags=["Monitoring & Topology"])


@router.get("/topology", response_model=TopologyResponse)
def get_topology(
    telemetry_source: Optional[str] = Query(default=None),
) -> TopologyResponse:
    """Return the NetworkX-computed directed service dependency graph."""
    return get_topology_data(telemetry_source=telemetry_source)


@router.get("/services", response_model=List[ServiceOut])
def get_services() -> List[ServiceOut]:
    """Return all discovered services with health, latency breakdown, and neighbors."""
    graph = build_dependency_graph()
    with db_session() as conn:
        rows = conn.execute("SELECT * FROM services ORDER BY name ASC").fetchall()

    result: List[ServiceOut] = []
    for r in rows:
        name = r["name"]
        upstream = sorted(graph.predecessors(name)) if name in graph else []
        downstream = sorted(graph.successors(name)) if name in graph else []
        result.append(
            ServiceOut(
                name=name,
                display_name=r["display_name"] or name,
                environment=r["environment"],
                health_status=r["health_status"],
                anomaly_status=r["anomaly_status"],
                avg_response_time_ms=round(float(r["avg_response_time_ms"]), 2),
                avg_local_processing_ms=round(float(r["avg_local_processing_ms"]), 2),
                avg_waiting_time_ms=round(float(r["avg_waiting_time_ms"]), 2),
                error_rate=round(float(r["error_rate"]), 4),
                cpu_usage=r["cpu_usage"],
                memory_usage=r["memory_usage"],
                last_seen_at=r["last_seen_at"],
                upstream_services=upstream,
                downstream_services=downstream,
            )
        )
    return result


@router.get("/overview", response_model=OverviewResponse)
def get_overview() -> OverviewResponse:
    """Return high-level system health summary, service table, and recent incidents."""
    services = get_services()
    total = len(services)
    healthy = sum(1 for s in services if s.health_status == "healthy")
    degraded = sum(1 for s in services if s.health_status == "degraded")
    critical = sum(1 for s in services if s.health_status == "critical")
    avg_resp = (
        round(sum(s.avg_response_time_ms for s in services) / total, 2)
        if total > 0
        else 0.0
    )

    with db_session() as conn:
        inc_rows = conn.execute(
            """
            SELECT incident_id, title, severity, status, started_at,
                   primary_root_cause, affected_services_json
            FROM incidents
            ORDER BY started_at DESC
            LIMIT 10
            """
        ).fetchall()
        active_count = conn.execute(
            "SELECT COUNT(*) AS c FROM incidents WHERE status = 'open'"
        ).fetchone()["c"]

    recent_incidents = [
        OverviewIncidentItem(
            incident_id=r["incident_id"],
            title=r["title"],
            severity=r["severity"],
            status=r["status"],
            started_at=r["started_at"],
            primary_root_cause=r["primary_root_cause"],
            affected_services=json.loads(r["affected_services_json"] or "[]"),
        )
        for r in inc_rows
    ]

    return OverviewResponse(
        total_services=total,
        healthy_services=healthy,
        degraded_services=degraded,
        critical_services=critical,
        active_incidents=int(active_count),
        avg_response_time_ms=avg_resp,
        services=services,
        recent_incidents=recent_incidents,
    )


@router.get("/metrics", response_model=MetricsResponse)
def get_metrics(
    service_name: Optional[str] = Query(default=None),
    telemetry_source: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
) -> MetricsResponse:
    """Return historical service metrics and computed baselines."""
    clauses = []
    params: list = []
    if service_name:
        clauses.append("service_name = ?")
        params.append(service_name)
    if telemetry_source:
        clauses.append("telemetry_source = ?")
        params.append(telemetry_source)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db_session() as conn:
        metric_rows = conn.execute(
            f"""
            SELECT * FROM service_metrics
            {where_sql}
            ORDER BY timestamp DESC
            LIMIT ?
            """,
            [*params, limit],
        ).fetchall()

        if service_name:
            base_rows = conn.execute(
                "SELECT * FROM historical_baselines WHERE service_name = ?",
                (service_name,),
            ).fetchall()
        else:
            base_rows = conn.execute(
                "SELECT * FROM historical_baselines ORDER BY service_name ASC"
            ).fetchall()

    metrics = [
        ServiceMetricPoint(
            service_name=r["service_name"],
            timestamp=r["timestamp"],
            response_time_ms=r["response_time_ms"],
            local_processing_ms=r["local_processing_ms"],
            waiting_time_ms=r["waiting_time_ms"],
            error_rate=r["error_rate"],
            request_count=r["request_count"],
            cpu_usage=r["cpu_usage"],
            memory_usage=r["memory_usage"],
            telemetry_source=r["telemetry_source"],
        )
        for r in reversed(metric_rows)
    ]

    baselines = [
        BaselineSummary(
            service_name=b["service_name"],
            sample_count=b["sample_count"],
            mean_local_ms=b["mean_local_ms"],
            std_local_ms=b["std_local_ms"],
            median_local_ms=b["median_local_ms"],
            p95_local_ms=b["p95_local_ms"],
            p99_local_ms=b["p99_local_ms"],
            mean_response_ms=b["mean_response_ms"],
            std_response_ms=b["std_response_ms"],
            mean_waiting_ms=b["mean_waiting_ms"],
            mean_error_rate=b["mean_error_rate"],
        )
        for b in base_rows
    ]

    return MetricsResponse(metrics=metrics, baselines=baselines)
