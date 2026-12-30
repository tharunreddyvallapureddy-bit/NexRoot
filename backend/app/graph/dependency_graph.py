import json
from collections import defaultdict
from typing import Dict, List, Optional, Set, Tuple

import networkx as nx

from app.database.db import db_session
from app.schemas.topology import (
    TopologyEdge,
    TopologyNode,
    TopologyResponse,
)


def build_dependency_graph(
    telemetry_source: Optional[str] = None,
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> nx.DiGraph:
    """Construct a NetworkX directed dependency graph from SQLite services & dependencies.

    Edge (u -> v) means service `u` calls/depends on service `v`.
    """
    graph = nx.DiGraph()

    with db_session(db_path) as conn:
        svc_rows = conn.execute(
            "SELECT * FROM services WHERE organization_id = ? ORDER BY name ASC",
            (organization_id,),
        ).fetchall()
        for row in svc_rows:
            graph.add_node(
                row["name"],
                service_name=row["name"],
                display_name=row["display_name"] or row["name"],
                health_status=row["health_status"],
                anomaly_status=row["anomaly_status"],
                response_time_ms=row["avg_response_time_ms"],
                local_processing_ms=row["avg_local_processing_ms"],
                waiting_time_ms=row["avg_waiting_time_ms"],
                error_rate=row["error_rate"],
                cpu_usage=row["cpu_usage"],
                memory_usage=row["memory_usage"],
            )

        if telemetry_source:
            dep_rows = conn.execute(
                """
                SELECT source_service, target_service,
                       SUM(call_count) AS call_count,
                       SUM(error_count) AS error_count,
                       AVG(avg_latency_ms) AS avg_latency_ms
                FROM service_dependencies
                WHERE organization_id = ? AND telemetry_source = ?
                GROUP BY source_service, target_service
                """,
                (organization_id, telemetry_source),
            ).fetchall()
        else:
            dep_rows = conn.execute(
                """
                SELECT source_service, target_service,
                       SUM(call_count) AS call_count,
                       SUM(error_count) AS error_count,
                       AVG(avg_latency_ms) AS avg_latency_ms
                FROM service_dependencies
                WHERE organization_id = ?
                GROUP BY source_service, target_service
                """,
                (organization_id,),
            ).fetchall()

        for dep in dep_rows:
            src = dep["source_service"]
            tgt = dep["target_service"]
            if src not in graph:
                graph.add_node(
                    src,
                    service_name=src,
                    display_name=src,
                    health_status="healthy",
                    anomaly_status="normal",
                    response_time_ms=0.0,
                    local_processing_ms=0.0,
                    waiting_time_ms=0.0,
                    error_rate=0.0,
                    cpu_usage=None,
                    memory_usage=None,
                )
            if tgt not in graph:
                graph.add_node(
                    tgt,
                    service_name=tgt,
                    display_name=tgt,
                    health_status="healthy",
                    anomaly_status="normal",
                    response_time_ms=0.0,
                    local_processing_ms=0.0,
                    waiting_time_ms=0.0,
                    error_rate=0.0,
                    cpu_usage=None,
                    memory_usage=None,
                )
            graph.add_edge(
                src,
                tgt,
                call_count=int(dep["call_count"] or 0),
                error_count=int(dep["error_count"] or 0),
                avg_latency_ms=round(float(dep["avg_latency_ms"] or 0.0), 3),
            )

    return graph


def get_callers(graph: nx.DiGraph, service_name: str) -> List[str]:
    """Return all upstream services that directly or transitively call `service_name`."""
    if service_name not in graph:
        return []
    return sorted(nx.ancestors(graph, service_name))


def get_dependencies(graph: nx.DiGraph, service_name: str) -> List[str]:
    """Return all downstream services that `service_name` directly or transitively depends on."""
    if service_name not in graph:
        return []
    return sorted(nx.descendants(graph, service_name))


def get_dependency_paths(graph: nx.DiGraph, source: str, target: str) -> List[List[str]]:
    """Return all simple directed dependency paths from caller `source` to callee `target`."""
    if source not in graph or target not in graph:
        return []
    return list(nx.all_simple_paths(graph, source=source, target=target))


def _compute_positions(graph: nx.DiGraph) -> Dict[str, Dict[str, float]]:
    """Compute clean topological column/row coordinates for React Flow."""
    if graph.number_of_nodes() == 0:
        return {}

    positions: Dict[str, Dict[str, float]] = {}
    try:
        generations = list(nx.topological_generations(graph))
    except nx.NetworkXUnfeasible:
        # Fallback if a cycle exists
        generations = [sorted(graph.nodes())]

    x_spacing = 290
    y_spacing = 150
    for col_idx, layer in enumerate(generations):
        sorted_layer = sorted(layer)
        total_height = (len(sorted_layer) - 1) * y_spacing
        y_offset = -total_height / 2.0 + 220
        for row_idx, node_name in enumerate(sorted_layer):
            positions[node_name] = {
                "x": float(col_idx * x_spacing + 60),
                "y": float(row_idx * y_spacing + y_offset),
            }
    return positions


def get_topology_data(
    telemetry_source: Optional[str] = None,
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> TopologyResponse:
    """Build React Flow-ready topology response from NetworkX graph and latest open incident."""
    graph = build_dependency_graph(
        telemetry_source=telemetry_source,
        organization_id=organization_id,
        db_path=db_path,
    )
    positions = _compute_positions(graph)

    root_cause_service: Optional[str] = None
    affected_set: Set[str] = set()

    with db_session(db_path) as conn:
        inc = conn.execute(
            """
            SELECT primary_root_cause, affected_services_json
            FROM incidents
            WHERE organization_id = ? AND status = 'open'
            ORDER BY started_at DESC
            LIMIT 1
            """,
            (organization_id,),
        ).fetchone()
        if inc:
            root_cause_service = inc["primary_root_cause"]
            try:
                affected_set = set(json.loads(inc["affected_services_json"] or "[]"))
            except json.JSONDecodeError:
                affected_set = set()

    # If a root cause is active, mark callers along paths to it as affected
    if root_cause_service and root_cause_service in graph:
        affected_set.add(root_cause_service)
        affected_set.update(nx.ancestors(graph, root_cause_service))

    nodes: List[TopologyNode] = []
    for node_name, attrs in graph.nodes(data=True):
        upstream = sorted(graph.predecessors(node_name))
        downstream = sorted(graph.successors(node_name))
        nodes.append(
            TopologyNode(
                id=node_name,
                service_name=node_name,
                display_name=attrs.get("display_name", node_name),
                health_status=attrs.get("health_status", "healthy"),
                anomaly_status=attrs.get("anomaly_status", "normal"),
                response_time_ms=round(float(attrs.get("response_time_ms", 0.0)), 2),
                local_processing_ms=round(float(attrs.get("local_processing_ms", 0.0)), 2),
                waiting_time_ms=round(float(attrs.get("waiting_time_ms", 0.0)), 2),
                error_rate=round(float(attrs.get("error_rate", 0.0)), 4),
                cpu_usage=attrs.get("cpu_usage"),
                memory_usage=attrs.get("memory_usage"),
                is_root_cause=(node_name == root_cause_service),
                is_affected=(node_name in affected_set and node_name != root_cause_service),
                upstream_services=upstream,
                downstream_services=downstream,
                position=positions.get(node_name, {"x": 0.0, "y": 0.0}),
            )
        )

    edges: List[TopologyEdge] = []
    for u, v, attrs in graph.edges(data=True):
        is_affected_path = False
        if root_cause_service and (
            v == root_cause_service or (u in affected_set and v in affected_set)
        ):
            is_affected_path = True
        edges.append(
            TopologyEdge(
                id=f"{u}->{v}",
                source=u,
                target=v,
                call_count=int(attrs.get("call_count", 0)),
                error_count=int(attrs.get("error_count", 0)),
                avg_latency_ms=float(attrs.get("avg_latency_ms", 0.0)),
                is_affected_path=is_affected_path,
            )
        )

    return TopologyResponse(
        nodes=nodes,
        edges=edges,
        root_cause_service=root_cause_service,
        affected_services=sorted(affected_set),
    )
