from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from app.anomaly.detector import detect_anomalies, update_historical_baselines
from app.core.live_events import live_broker
from app.database.db import db_session
from app.root_cause.pipeline import run_root_cause_pipeline


def _auto_resolve_open_incidents(
    organization_id: str,
    telemetry_source: str,
    db_path: Optional[str] = None,
) -> int:
    """Resolve open incidents for this organization when no active anomalies remain."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE incidents
            SET status = 'resolved', resolved_at = ?
            WHERE organization_id = ? AND telemetry_source = ? AND status = 'open'
            """,
            (now_iso, organization_id, telemetry_source),
        )
        return cur.rowcount or 0


def _has_recent_open_incident(
    organization_id: str,
    telemetry_source: str,
    cooldown_seconds: int = 120,
    db_path: Optional[str] = None,
) -> Optional[str]:
    """Return an existing open incident_id created within cooldown_seconds to prevent duplicates."""
    cutoff = (datetime.now(timezone.utc) - timedelta(seconds=cooldown_seconds)).isoformat()
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT incident_id FROM incidents
            WHERE organization_id = ?
              AND telemetry_source = ?
              AND status = 'open'
              AND started_at >= ?
            ORDER BY started_at DESC
            LIMIT 1
            """,
            (organization_id, telemetry_source, cutoff),
        ).fetchone()
        return row["incident_id"] if row else None


def process_live_telemetry_update(
    organization_id: str,
    telemetry_source: str = "real",
    ingested_traces: int = 0,
    ingested_spans: int = 0,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Automatically track incoming telemetry over time, update baselines, and run root-cause analysis.

    - When anomalies are detected: creates a new incident (unless one was just opened within cooldown)
      via run_root_cause_pipeline and broadcasts `incident_detected`.
    - When system is healthy: updates rolling historical baselines, auto-resolves any open
      incidents, and broadcasts `incident_resolved` if any were closed.
    - Always broadcasts `telemetry_ingested` so live dashboards update immediately.
    """
    anomalies = detect_anomalies(
        telemetry_source=telemetry_source,
        organization_id=organization_id,
        persist=False,
        db_path=db_path,
    )

    incident_id: Optional[str] = None
    resolved_count = 0

    if not anomalies:
        # Healthy window: update rolling baselines and auto-resolve any open incidents
        update_historical_baselines(
            telemetry_source=telemetry_source,
            organization_id=organization_id,
            db_path=db_path,
        )
        resolved_count = _auto_resolve_open_incidents(
            organization_id=organization_id,
            telemetry_source=telemetry_source,
            db_path=db_path,
        )
        if resolved_count > 0:
            live_broker.publish(
                organization_id,
                "incident_resolved",
                {"resolved_count": resolved_count, "telemetry_source": telemetry_source},
            )
    else:
        existing_id = _has_recent_open_incident(
            organization_id=organization_id,
            telemetry_source=telemetry_source,
            db_path=db_path,
        )
        if existing_id:
            incident_id = existing_id
        else:
            analysis = run_root_cause_pipeline(
                telemetry_source=telemetry_source,
                title_prefix="Live Incident",
                organization_id=organization_id,
                db_path=db_path,
            )
            if analysis:
                incident_id = analysis.incident.incident_id
                live_broker.publish(
                    organization_id,
                    "incident_detected",
                    {
                        "incident_id": incident_id,
                        "primary_root_cause": analysis.incident.primary_root_cause,
                        "severity": analysis.incident.severity,
                        "telemetry_source": telemetry_source,
                    },
                )

    live_broker.publish(
        organization_id,
        "telemetry_ingested",
        {
            "ingested_traces": ingested_traces,
            "ingested_spans": ingested_spans,
            "anomalies_count": len(anomalies),
            "incident_id": incident_id,
            "resolved_count": resolved_count,
            "telemetry_source": telemetry_source,
        },
    )

    return {
        "anomalies_count": len(anomalies),
        "incident_id": incident_id,
        "resolved_count": resolved_count,
    }
