from typing import List
from app.graph.dependency_graph import build_dependency_graph
from app.root_cause.ranker import RootCauseAnalysisResult


def generate_investigation_summary(
    incident_id: str,
    analysis: RootCauseAnalysisResult,
    telemetry_source: str = "real",
    organization_id: str = "DEFAULT",
    db_path: str | None = None,
) -> str:
    """Generate an evidence-based investigation summary from actual root-cause ranking outputs.

    Never invents telemetry or presents ranking scores as calibrated probabilities.
    """
    if analysis.is_inconclusive or not analysis.candidates:
        lines = [
            f"INCIDENT: {incident_id}",
            "PRIMARY SUSPECTED ROOT CAUSE: INCONCLUSIVE — INSUFFICIENT EVIDENCE",
            "",
            "Investigation Summary:",
            "Available telemetry does not provide sufficient evidence to isolate a single root-cause service.",
            f"Trace completeness score: {analysis.trace_completeness_score:.2f}.",
        ]
        if analysis.incomplete_trace_warnings:
            lines.append("")
            lines.append("TRACE COMPLETENESS WARNINGS:")
            for w in analysis.incomplete_trace_warnings:
                lines.append(f"- {w}")
        lines.append("")
        lines.append("RECOMMENDED INVESTIGATION:")
        lines.append(
            "Verify OpenTelemetry instrumentation coverage across missing spans and collect additional baseline samples before attributing root cause."
        )
        return "\n".join(lines)

    primary = analysis.candidates[0]
    graph = build_dependency_graph(
        telemetry_source=telemetry_source,
        organization_id=organization_id,
        db_path=db_path,
    )

    direct_callers: List[str] = []
    indirect_callers: List[str] = []
    if primary.service_name in graph:
        direct_callers = sorted(graph.predecessors(primary.service_name))
        all_affected = set(analysis.affected_services) - {primary.service_name}
        indirect_callers = sorted(all_affected - set(direct_callers))

    symptom = (
        "Cascading latency and error propagation"
        if analysis.error_count > 0
        else "Cascading latency propagation"
    )

    lines = [
        f"INCIDENT: {incident_id}",
        f"PRIMARY SUSPECTED ROOT CAUSE: {primary.service_name.upper()} (Rank 1 — Score: {primary.total_score:.1f} pts; requires engineering verification)",
        "",
        "Investigation Summary:",
        (
            f"{primary.service_name} is identified as the strongest suspected root-cause candidate "
            f"(observed local processing: {primary.current_local_ms:.1f} ms vs. historical baseline {primary.baseline_local_ms:.1f} ms)."
        ),
    ]

    if direct_callers:
        lines.append(
            f"The dependency graph confirms {primary.service_name} is an upstream dependency of {', '.join(direct_callers)}."
        )
    if primary.waiting_propagation_score >= 0.4:
        lines.append(
            "Dependent caller services experienced elevated downstream waiting time while their own local processing remained near baseline."
        )

    lines.extend(
        [
            "",
            "IMPACT ANALYSIS:",
            f"- Primary suspected service: {primary.service_name}",
            f"- Directly affected callers: {', '.join(direct_callers) if direct_callers else 'None observed'}",
            f"- Indirectly affected services: {', '.join(indirect_callers) if indirect_callers else 'None observed'}",
            f"- Main symptom: {symptom}",
            "",
            "SUPPORTING EVIDENCE (Observed & Inferred):",
        ]
    )

    for idx, ev in enumerate(primary.evidence, start=1):
        lines.append(f"{idx}. {ev}")

    lines.extend(
        [
            "",
            f"TRACE COMPLETENESS: {analysis.trace_completeness_score:.2f}",
        ]
    )
    if analysis.incomplete_trace_warnings:
        for w in analysis.incomplete_trace_warnings:
            lines.append(f"- Warning: {w}")

    svc_lower = primary.service_name.lower()
    if "database" in svc_lower or "db" in svc_lower:
        rec = f"Investigate {primary.service_name} slow queries, lock contention, connection pool saturation, and disk/CPU utilization."
    elif "payment" in svc_lower:
        rec = f"Investigate {primary.service_name} internal processing bottlenecks, third-party payment gateway timeouts, and thread pool saturation."
    else:
        rec = f"Investigate {primary.service_name} internal execution paths, CPU/memory pressure, and recent deployments."

    lines.extend(
        [
            "",
            "RECOMMENDED INVESTIGATION:",
            rec,
        ]
    )
    return "\n".join(lines)
