import json
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from app.anomaly.detector import DetectedAnomaly
from app.core.config import settings
from app.database.db import db_session
from app.graph.dependency_graph import build_dependency_graph, get_callers


@dataclass
class RankedCandidate:
    rank: int
    service_name: str
    total_score: float
    local_anomaly_score: float
    temporal_precedence_score: float
    dependency_evidence_score: float
    waiting_propagation_score: float
    error_correlation_score: float
    trace_completeness_factor: float
    current_local_ms: float
    baseline_local_ms: float
    current_waiting_ms: float
    error_onset_at: Optional[str]
    evidence: List[str]
    summary_text: str


@dataclass
class RootCauseAnalysisResult:
    candidates: List[RankedCandidate]
    affected_services: List[str]
    trace_completeness_score: float
    incomplete_trace_warnings: List[str]
    is_inconclusive: bool
    overall_latency_increase_pct: float
    error_count: int


def _parse_iso(ts: str) -> float:
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


def rank_root_causes(
    anomalies: List[DetectedAnomaly],
    telemetry_source: Optional[str] = None,
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> RootCauseAnalysisResult:
    """Evaluate candidate services across 5 weighted evidence signals + trace completeness."""
    graph = build_dependency_graph(
        telemetry_source=telemetry_source,
        organization_id=organization_id,
        db_path=db_path,
    )

    with db_session(db_path) as conn:
        svc_rows = {
            r["name"]: dict(r)
            for r in conn.execute(
                "SELECT * FROM services WHERE organization_id = ?",
                (organization_id,),
            ).fetchall()
        }
        base_rows = {
            r["service_name"]: dict(r)
            for r in conn.execute(
                "SELECT * FROM historical_baselines WHERE organization_id = ?",
                (organization_id,),
            ).fetchall()
        }

        if telemetry_source:
            trace_rows = conn.execute(
                """
                SELECT trace_id, is_complete, completeness_score, missing_span_notes, error_count
                FROM traces
                WHERE organization_id = ? AND telemetry_source = ?
                ORDER BY start_time_ns DESC
                LIMIT 20
                """,
                (organization_id, telemetry_source),
            ).fetchall()
        else:
            trace_rows = conn.execute(
                """
                SELECT trace_id, is_complete, completeness_score, missing_span_notes, error_count
                FROM traces
                WHERE organization_id = ?
                ORDER BY start_time_ns DESC
                LIMIT 20
                """,
                (organization_id,),
            ).fetchall()

    # Trace completeness factor & warnings
    if trace_rows:
        completeness_scores = [float(r["completeness_score"]) for r in trace_rows]
        avg_completeness = round(sum(completeness_scores) / len(completeness_scores), 3)
        warnings = [
            r["missing_span_notes"]
            for r in trace_rows
            if not r["is_complete"] and r["missing_span_notes"]
        ]
        total_trace_errors = sum(int(r["error_count"]) for r in trace_rows)
    else:
        avg_completeness = 0.0
        warnings = ["No trace telemetry available for completeness verification."]
        total_trace_errors = 0

    # Group anomalies by service
    anomalies_by_svc: Dict[str, List[DetectedAnomaly]] = {}
    for a in anomalies:
        anomalies_by_svc.setdefault(a.service_name, []).append(a)

    # Identify earliest anomaly timestamp per service
    svc_earliest_ts: Dict[str, Tuple[float, str]] = {}
    for svc, svc_anoms in anomalies_by_svc.items():
        earliest = min(svc_anoms, key=lambda a: _parse_iso(a.detected_at))
        svc_earliest_ts[svc] = (_parse_iso(earliest.detected_at), earliest.detected_at)

    all_times = [v[0] for v in svc_earliest_ts.values() if v[0] > 0]
    min_ts = min(all_times) if all_times else 0.0
    max_ts = max(all_times) if all_times else 0.0
    time_span = max(1.0, max_ts - min_ts)

    # Candidate services: all services with anomalies, or all known services if anomalies exist
    candidate_names = sorted(anomalies_by_svc.keys()) if anomalies_by_svc else []
    if not candidate_names:
        return RootCauseAnalysisResult(
            candidates=[],
            affected_services=[],
            trace_completeness_score=avg_completeness,
            incomplete_trace_warnings=warnings[:5],
            is_inconclusive=True,
            overall_latency_increase_pct=0.0,
            error_count=total_trace_errors,
        )

    # Also include direct dependencies of anomalous services in case root cause is a silent/partial node
    expanded_candidates = set(candidate_names)
    for svc in candidate_names:
        if svc in graph:
            expanded_candidates.update(graph.successors(svc))

    # Normalize weights
    w_local = settings.weight_local_anomaly
    w_temp = settings.weight_temporal_precedence
    w_dep = settings.weight_dependency
    w_wait = settings.weight_waiting_propagation
    w_err = settings.weight_error_correlation
    w_sum = max(1e-6, w_local + w_temp + w_dep + w_wait + w_err)

    scored: List[RankedCandidate] = []
    for svc in sorted(expanded_candidates):
        svc_info = svc_rows.get(svc, {})
        base_info = base_rows.get(svc, {})
        svc_anoms = anomalies_by_svc.get(svc, [])

        current_local = float(svc_info.get("avg_local_processing_ms", 0.0))
        baseline_local = float(base_info.get("mean_local_ms", current_local))
        current_wait = float(svc_info.get("avg_waiting_time_ms", 0.0))
        error_rate = float(svc_info.get("error_rate", 0.0))

        # 1. Local Processing Anomaly Score [0..1]
        local_anoms = [a for a in svc_anoms if a.anomaly_type == "local_processing"]
        if local_anoms:
            max_z = max(a.z_score for a in local_anoms)
            local_score = min(1.0, max_z / 8.0)
        elif baseline_local > 0 and current_local > baseline_local * 1.5:
            local_score = min(0.6, (current_local - baseline_local) / max(baseline_local * 4.0, 50.0))
        else:
            local_score = 0.0

        # 2. Temporal Precedence Score [0..1]
        onset_iso: Optional[str] = None
        if svc in svc_earliest_ts:
            t_val, onset_iso = svc_earliest_ts[svc]
            if max_ts > min_ts:
                temporal_score = max(0.1, 1.0 - ((t_val - min_ts) / time_span) * 0.85)
            else:
                temporal_score = 0.7  # simultaneous detection
        else:
            temporal_score = 0.0

        # 3. Dependency Evidence Score [0..1]
        # How many callers of `svc` are anomalous or waiting?
        callers = get_callers(graph, svc)
        anomalous_callers = [c for c in callers if c in anomalies_by_svc]
        if callers:
            dep_score = min(1.0, len(anomalous_callers) / len(callers))
            # Boost slightly if this service has callers AND local anomaly
            if local_score > 0.3 and anomalous_callers:
                dep_score = max(dep_score, 0.75)
        else:
            # Leaf/entry service with no callers
            dep_score = 0.15 if local_score > 0.4 else 0.0

        # 4. Waiting-Time Propagation Score [0..1]
        # Check if callers have elevated waiting time while their local processing is relatively normal
        wait_prop_hits = 0
        for caller in callers:
            c_anoms = anomalies_by_svc.get(caller, [])
            has_wait = any(a.anomaly_type == "waiting_time" for a in c_anoms)
            has_local = any(a.anomaly_type == "local_processing" for a in c_anoms)
            if has_wait and not has_local:
                wait_prop_hits += 1
            elif has_wait:
                wait_prop_hits += 0.5
        wait_prop_score = min(1.0, wait_prop_hits / max(1, len(callers))) if callers else 0.0

        # 5. Error Correlation Score [0..1]
        err_anoms = [a for a in svc_anoms if a.anomaly_type == "error_rate"]
        caller_errors = sum(
            1 for c in callers if float(svc_rows.get(c, {}).get("error_rate", 0.0)) > 0.0
        )
        if err_anoms or error_rate > 0.0:
            err_score = min(1.0, 0.5 + error_rate + 0.15 * caller_errors)
        elif caller_errors > 0 and local_score > 0.2:
            err_score = min(0.7, 0.25 * caller_errors)
        else:
            err_score = 0.0

        raw_weighted = (
            w_local * local_score
            + w_temp * temporal_score
            + w_dep * dep_score
            + w_wait * wait_prop_score
            + w_err * err_score
        ) / w_sum

        completeness_factor = max(0.25, avg_completeness) if avg_completeness > 0 else 0.5
        total_score = round(raw_weighted * completeness_factor * 100.0, 2)

        # Build factual, non-fabricated evidence list
        evidence: List[str] = []
        if local_score >= 0.25:
            evidence.append(
                f"Observed local processing time increased from {baseline_local:.1f} ms baseline to {current_local:.1f} ms."
            )
        elif current_wait > current_local * 2.0 and current_wait > 50.0:
            evidence.append(
                f"Observed {current_wait:.1f} ms downstream waiting time vs. {current_local:.1f} ms local processing (primarily waiting on dependencies)."
            )
        if onset_iso:
            evidence.append(f"First abnormal behavior detected at {onset_iso}.")
        if anomalous_callers:
            evidence.append(
                f"Upstream callers showing anomalies: {', '.join(anomalous_callers)}."
            )
        if wait_prop_hits > 0:
            evidence.append(
                "Downstream waiting-time propagation observed in dependent callers while their local processing stayed near baseline."
            )
        if err_score >= 0.3:
            evidence.append(
                f"Error correlation observed (service error rate: {error_rate * 100:.1f}%)."
            )
        if avg_completeness < 0.9:
            evidence.append(
                f"Trace completeness is {avg_completeness:.2f}; missing spans reduce diagnostic certainty."
            )

        summary_text = (
            f"{svc} scored {total_score:.1f} pts "
            f"(local={local_score:.2f}, temporal={temporal_score:.2f}, "
            f"dependency={dep_score:.2f}, waiting_prop={wait_prop_score:.2f}, error={err_score:.2f})."
        )

        scored.append(
            RankedCandidate(
                rank=0,
                service_name=svc,
                total_score=total_score,
                local_anomaly_score=round(local_score, 3),
                temporal_precedence_score=round(temporal_score, 3),
                dependency_evidence_score=round(dep_score, 3),
                waiting_propagation_score=round(wait_prop_score, 3),
                error_correlation_score=round(err_score, 3),
                trace_completeness_factor=round(completeness_factor, 3),
                current_local_ms=round(current_local, 2),
                baseline_local_ms=round(baseline_local, 2),
                current_waiting_ms=round(current_wait, 2),
                error_onset_at=onset_iso,
                evidence=evidence,
                summary_text=summary_text,
            )
        )

    scored.sort(key=lambda c: c.total_score, reverse=True)
    top_three = scored[:3]
    for idx, cand in enumerate(top_three, start=1):
        cand.rank = idx

    # Compute overall latency increase across anomalous services
    pct_increases = []
    for svc in candidate_names:
        cur_resp = float(svc_rows.get(svc, {}).get("avg_response_time_ms", 0.0))
        base_resp = float(base_rows.get(svc, {}).get("mean_response_ms", cur_resp))
        if base_resp > 0:
            pct_increases.append(((cur_resp - base_resp) / base_resp) * 100.0)
    overall_pct = round(max(pct_increases), 1) if pct_increases else 0.0

    # Inconclusive check
    is_inconclusive = False
    if not top_three or top_three[0].total_score < 20.0:
        is_inconclusive = True
    elif avg_completeness < 0.5 and top_three[0].local_anomaly_score < 0.3:
        is_inconclusive = True

    affected_services = sorted(set(candidate_names))

    return RootCauseAnalysisResult(
        candidates=top_three,
        affected_services=affected_services,
        trace_completeness_score=avg_completeness,
        incomplete_trace_warnings=warnings[:5],
        is_inconclusive=is_inconclusive,
        overall_latency_increase_pct=overall_pct,
        error_count=total_trace_errors,
    )
