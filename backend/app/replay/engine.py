import time
from typing import Optional

from app.anomaly.detector import update_historical_baselines
from app.database.db import db_session
from app.fault_injection.engine import build_cascading_trace, ensure_baseline_history
from app.root_cause.pipeline import run_root_cause_pipeline
from app.schemas.simulation import ReplayRequest, ReplayResponse
from app.telemetry.processor import ingest_spans
from app.telemetry.synthetic import seed_synthetic_traces


def execute_incident_replay(
    req: ReplayRequest,
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> ReplayResponse:
    """Execute an interactive incident replay scenario through the full backend pipeline."""
    if req.reset:
        seed_synthetic_traces(
            count=1,
            include_error_trace=False,
            organization_id=organization_id,
            db_path=db_path,
        )
        with db_session(db_path) as conn:
            conn.execute(
                "UPDATE services SET health_status = 'healthy', anomaly_status = 'normal', updated_at = datetime('now') WHERE organization_id = ?",
                (organization_id,),
            )
        update_historical_baselines(
            telemetry_source="synthetic",
            organization_id=organization_id,
            db_path=db_path,
        )
        return ReplayResponse(
            scenario_name="Reset to Normal Baseline",
            analysis=None,
            message="System metrics and service health restored to normal baseline.",
        )

    ensure_baseline_history(organization_id=organization_id, db_path=db_path)

    spans = build_cascading_trace(
        local_ms=req.service_latencies,
        error_services=req.error_services,
        base_time_ns=time.time_ns(),
    )
    ingest_spans(
        spans,
        telemetry_source="replay",
        organization_id=organization_id,
        db_path=db_path,
    )

    analysis = run_root_cause_pipeline(
        telemetry_source="replay",
        title_prefix=f"Replay ({req.scenario_name})",
        organization_id=organization_id,
        db_path=db_path,
    )

    msg = (
        f"Replay '{req.scenario_name}' analyzed. Primary suspected root cause: {analysis.incident.primary_root_cause}."
        if analysis and analysis.incident.primary_root_cause
        else f"Replay '{req.scenario_name}' completed with no significant anomalies."
    )
    return ReplayResponse(
        scenario_name=req.scenario_name,
        analysis=analysis,
        message=msg,
    )
