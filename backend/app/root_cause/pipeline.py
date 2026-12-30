import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from app.anomaly.detector import DetectedAnomaly, detect_anomalies
from app.database.db import db_session
from app.root_cause.ranker import RootCauseAnalysisResult, rank_root_causes
from app.root_cause.summary import generate_investigation_summary
from app.schemas.incident import (
    IncidentAnalysisOut,
    IncidentOut,
    RootCauseCandidateOut,
    TimelineEventOut,
)


def run_root_cause_pipeline(
    telemetry_source: Optional[str] = None,
    title_prefix: str = "Automated Incident",
    min_samples: Optional[int] = None,
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> Optional[IncidentAnalysisOut]:
    """Run anomaly detection, root-cause ranking, and summary generation.

    Returns IncidentAnalysisOut if anomalies are detected, or None when the system is healthy.
    """
    anomalies = detect_anomalies(
        min_samples=min_samples,
        telemetry_source=telemetry_source,
        organization_id=organization_id,
        persist=False,
        db_path=db_path,
    )
    if not anomalies:
        return None

    incident_id = f"INC-{uuid.uuid4().hex[:6].upper()}"
    src = telemetry_source or "real"
    analysis = rank_root_causes(
        anomalies=anomalies,
        telemetry_source=telemetry_source,
        organization_id=organization_id,
        db_path=db_path,
    )
    summary_text = generate_investigation_summary(
        incident_id=incident_id,
        analysis=analysis,
        telemetry_source=src,
        organization_id=organization_id,
        db_path=db_path,
    )

    started_at = min(a.detected_at for a in anomalies)
    severity = "critical" if any(a.severity == "critical" for a in anomalies) else "warning"
    primary_rc = (
        None
        if (analysis.is_inconclusive or not analysis.candidates)
        else analysis.candidates[0].service_name
    )
    title = (
        f"{title_prefix}: {primary_rc} Anomaly"
        if primary_rc
        else f"{title_prefix}: Inconclusive Multi-Service Degradation"
    )

    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO incidents (
                incident_id, organization_id, title, severity, status, started_at,
                affected_services_json, primary_root_cause,
                overall_latency_increase_pct, error_count,
                trace_completeness_score, is_inconclusive,
                investigation_summary, telemetry_source
            ) VALUES (?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                incident_id,
                organization_id,
                title,
                severity,
                started_at,
                json.dumps(analysis.affected_services),
                primary_rc,
                analysis.overall_latency_increase_pct,
                analysis.error_count,
                analysis.trace_completeness_score,
                1 if analysis.is_inconclusive else 0,
                summary_text,
                src,
            ),
        )

        for a in anomalies:
            conn.execute(
                """
                INSERT INTO anomalies (
                    organization_id, incident_id, service_name, anomaly_type, detected_at,
                    observed_value, baseline_value, z_score, severity,
                    details_json, telemetry_source
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    organization_id,
                    incident_id,
                    a.service_name,
                    a.anomaly_type,
                    a.detected_at,
                    a.observed_value,
                    a.baseline_value,
                    a.z_score,
                    a.severity,
                    json.dumps(a.details),
                    src,
                ),
            )

        for c in analysis.candidates:
            conn.execute(
                """
                INSERT INTO root_cause_results (
                    organization_id, incident_id, rank, service_name, total_score,
                    local_anomaly_score, temporal_precedence_score,
                    dependency_evidence_score, waiting_propagation_score,
                    error_correlation_score, trace_completeness_factor,
                    current_local_ms, baseline_local_ms, current_waiting_ms,
                    error_onset_at, evidence_json, summary_text
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    organization_id,
                    incident_id,
                    c.rank,
                    c.service_name,
                    c.total_score,
                    c.local_anomaly_score,
                    c.temporal_precedence_score,
                    c.dependency_evidence_score,
                    c.waiting_propagation_score,
                    c.error_correlation_score,
                    c.trace_completeness_factor,
                    c.current_local_ms,
                    c.baseline_local_ms,
                    c.current_waiting_ms,
                    c.error_onset_at,
                    json.dumps(c.evidence),
                    c.summary_text,
                ),
            )

    return get_incident_analysis(incident_id, db_path=db_path)


def list_incidents(
    organization_id: Optional[str] = None,
    db_path: Optional[str] = None,
) -> List[IncidentOut]:
    """Return all recorded incidents ordered by most recent first."""
    with db_session(db_path) as conn:
        if organization_id:
            rows = conn.execute(
                "SELECT * FROM incidents WHERE organization_id = ? ORDER BY started_at DESC",
                (organization_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM incidents ORDER BY started_at DESC"
            ).fetchall()

        result: List[IncidentOut] = []
        for r in rows:
            rc_rows = conn.execute(
                "SELECT service_name FROM root_cause_results WHERE incident_id = ? ORDER BY rank ASC",
                (r["incident_id"],),
            ).fetchall()
            result.append(
                IncidentOut(
                    incident_id=r["incident_id"],
                    title=r["title"],
                    severity=r["severity"],
                    status=r["status"],
                    started_at=r["started_at"],
                    resolved_at=r["resolved_at"],
                    affected_services=json.loads(r["affected_services_json"] or "[]"),
                    primary_root_cause=r["primary_root_cause"],
                    top_three_candidates=[c["service_name"] for c in rc_rows],
                    overall_latency_increase_pct=r["overall_latency_increase_pct"],
                    error_count=r["error_count"],
                    trace_completeness_score=r["trace_completeness_score"],
                    is_inconclusive=bool(r["is_inconclusive"]),
                    telemetry_source=r["telemetry_source"],
                )
            )
    return result


def get_incident_analysis(
    incident_id: str,
    organization_id: Optional[str] = None,
    db_path: Optional[str] = None,
) -> Optional[IncidentAnalysisOut]:
    """Return full incident analysis, top-3 ranked candidates, and investigation summary."""
    with db_session(db_path) as conn:
        if organization_id:
            r = conn.execute(
                "SELECT * FROM incidents WHERE incident_id = ? AND organization_id = ?",
                (incident_id, organization_id),
            ).fetchone()
        else:
            r = conn.execute(
                "SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)
            ).fetchone()
        if not r:
            return None

        rc_rows = conn.execute(
            "SELECT * FROM root_cause_results WHERE incident_id = ? ORDER BY rank ASC",
            (incident_id,),
        ).fetchall()

        incomplete_rows = conn.execute(
            """
            SELECT missing_span_notes FROM traces
            WHERE is_complete = 0 AND missing_span_notes IS NOT NULL
            ORDER BY start_time_ns DESC LIMIT 5
            """
        ).fetchall()

    candidates = [
        RootCauseCandidateOut(
            rank=c["rank"],
            service_name=c["service_name"],
            total_score=c["total_score"],
            local_anomaly_score=c["local_anomaly_score"],
            temporal_precedence_score=c["temporal_precedence_score"],
            dependency_evidence_score=c["dependency_evidence_score"],
            waiting_propagation_score=c["waiting_propagation_score"],
            error_correlation_score=c["error_correlation_score"],
            trace_completeness_factor=c["trace_completeness_factor"],
            current_local_ms=c["current_local_ms"],
            baseline_local_ms=c["baseline_local_ms"],
            current_waiting_ms=c["current_waiting_ms"],
            error_onset_at=c["error_onset_at"],
            evidence=json.loads(c["evidence_json"] or "[]"),
            summary_text=c["summary_text"] or "",
        )
        for c in rc_rows
    ]

    inc_out = IncidentOut(
        incident_id=r["incident_id"],
        title=r["title"],
        severity=r["severity"],
        status=r["status"],
        started_at=r["started_at"],
        resolved_at=r["resolved_at"],
        affected_services=json.loads(r["affected_services_json"] or "[]"),
        primary_root_cause=r["primary_root_cause"],
        top_three_candidates=[c.service_name for c in candidates],
        overall_latency_increase_pct=r["overall_latency_increase_pct"],
        error_count=r["error_count"],
        trace_completeness_score=r["trace_completeness_score"],
        is_inconclusive=bool(r["is_inconclusive"]),
        telemetry_source=r["telemetry_source"],
    )

    return IncidentAnalysisOut(
        incident=inc_out,
        candidates=candidates,
        investigation_summary=r["investigation_summary"] or "",
        incomplete_trace_warnings=[ir["missing_span_notes"] for ir in incomplete_rows],
    )


def get_incident_timeline(
    incident_id: str,
    service_name: Optional[str] = None,
    event_type: Optional[str] = None,
    db_path: Optional[str] = None,
) -> List[TimelineEventOut]:
    """Return chronological anomaly events for an incident, flagging the earliest event."""
    clauses = ["incident_id = ?"]
    params: list = [incident_id]
    if service_name:
        clauses.append("service_name = ?")
        params.append(service_name)
    if event_type:
        clauses.append("anomaly_type = ?")
        params.append(event_type)

    with db_session(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM anomalies
            WHERE {' AND '.join(clauses)}
            ORDER BY detected_at ASC, id ASC
            """,
            params,
        ).fetchall()

    events: List[TimelineEventOut] = []
    for idx, r in enumerate(rows):
        events.append(
            TimelineEventOut(
                id=r["id"],
                incident_id=r["incident_id"],
                service_name=r["service_name"],
                event_type=r["anomaly_type"],
                timestamp=r["detected_at"],
                observed_value=r["observed_value"],
                baseline_value=r["baseline_value"],
                z_score=r["z_score"],
                severity=r["severity"],
                is_earliest=(idx == 0),
                details=json.loads(r["details_json"] or "{}"),
            )
        )
    return events
