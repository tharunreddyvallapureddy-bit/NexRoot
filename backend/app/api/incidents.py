from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query

from app.root_cause.pipeline import (
    get_incident_analysis,
    get_incident_timeline,
    list_incidents,
    run_root_cause_pipeline,
)
from app.schemas.incident import (
    IncidentAnalysisOut,
    IncidentOut,
    TimelineEventOut,
)

router = APIRouter(prefix="/incidents", tags=["Incidents & Root Cause"])


@router.get("", response_model=List[IncidentOut])
def get_incidents() -> List[IncidentOut]:
    """List all recorded incidents."""
    return list_incidents()


@router.post("/analyze", response_model=Optional[IncidentAnalysisOut])
def analyze_current_telemetry(
    telemetry_source: Optional[str] = Query(default=None),
) -> Optional[IncidentAnalysisOut]:
    """Run anomaly detection and root-cause ranking on current telemetry."""
    return run_root_cause_pipeline(telemetry_source=telemetry_source)


@router.get("/{incident_id}/analysis", response_model=IncidentAnalysisOut)
def get_analysis(incident_id: str) -> IncidentAnalysisOut:
    """Return top-3 root-cause candidates and investigation summary for an incident."""
    analysis = get_incident_analysis(incident_id)
    if not analysis:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_id}' not found")
    return analysis


@router.get("/{incident_id}/timeline", response_model=List[TimelineEventOut])
def get_timeline(
    incident_id: str,
    service_name: Optional[str] = Query(default=None),
    event_type: Optional[str] = Query(default=None),
) -> List[TimelineEventOut]:
    """Return chronological anomaly timeline for an incident."""
    return get_incident_timeline(
        incident_id=incident_id,
        service_name=service_name,
        event_type=event_type,
    )
