from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from app.core.auth import OrgContext, require_active_subscription, require_permission
from app.core.config import settings

from app.schemas.trace import (
    SyntheticGenerateRequest,
    TraceDetailOut,
    TraceIngestRequest,
    TraceIngestResponse,
    TraceSummaryOut,
)
from app.telemetry.processor import get_trace_detail, ingest_spans, list_traces
from app.telemetry.synthetic import seed_synthetic_traces

router = APIRouter(prefix="/traces", tags=["Traces"])


@router.post("/ingest", response_model=TraceIngestResponse)
def ingest_trace_batch(
    payload: TraceIngestRequest,
    ctx: OrgContext = Depends(require_permission("integrations:manage")),
) -> TraceIngestResponse:
    """Ingest OpenTelemetry-compatible spans, validate traces, and persist metrics."""
    res = ingest_spans(
        spans=payload.spans,
        telemetry_source=payload.telemetry_source,
        organization_id=ctx.organization_id,
    )
    if res.ingested_spans > 0:
        from app.telemetry.live_tracker import process_live_telemetry_update

        process_live_telemetry_update(
            organization_id=ctx.organization_id,
            telemetry_source=payload.telemetry_source,
            ingested_traces=res.ingested_traces,
            ingested_spans=res.ingested_spans,
        )
    return res


@router.post("/synthetic", response_model=TraceIngestResponse)
def generate_synthetic_traces(
    payload: SyntheticGenerateRequest,
    ctx: OrgContext = Depends(require_permission("simulations:run")),
) -> TraceIngestResponse:
    """Generate isolated synthetic traces for demonstration and testing (Demo accounts only)."""
    if settings.mode != "demo" and not ctx.is_demo_org:
        raise HTTPException(
            status_code=403,
            detail="Synthetic telemetry generation is only available for demo accounts.",
        )
    return seed_synthetic_traces(
        count=payload.count,
        include_error_trace=payload.include_error_trace,
        organization_id=ctx.organization_id,
    )


@router.get("", response_model=List[TraceSummaryOut])
def get_traces(
    status: Optional[str] = Query(default=None),
    telemetry_source: Optional[str] = Query(default=None),
    is_complete: Optional[bool] = Query(default=None),
    service_name: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    ctx: OrgContext = Depends(require_active_subscription),
) -> List[TraceSummaryOut]:
    """List ingested traces with optional filtering. Viewers cannot access raw traces."""
    if ctx.role == "viewer":
        raise HTTPException(status_code=403, detail="Viewer role cannot access raw traces.")
    allowed = ctx.assigned_service_ids if ctx.role == "developer" else None
    return list_traces(
        status=status,
        telemetry_source=telemetry_source,
        is_complete=is_complete,
        service_name=service_name,
        organization_id=ctx.organization_id,
        allowed_services=allowed,
        limit=limit,
        offset=offset,
    )


@router.get("/{trace_id}", response_model=TraceDetailOut)
def get_trace(
    trace_id: str,
    ctx: OrgContext = Depends(require_active_subscription),
) -> TraceDetailOut:
    """Retrieve a specific trace and all of its spans."""
    if ctx.role == "viewer":
        raise HTTPException(status_code=403, detail="Viewer role cannot access raw traces.")
    detail = get_trace_detail(trace_id, organization_id=ctx.organization_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found")
    return detail
