from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query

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
def ingest_trace_batch(payload: TraceIngestRequest) -> TraceIngestResponse:
    """Ingest OpenTelemetry-compatible spans, validate traces, and persist metrics."""
    return ingest_spans(
        spans=payload.spans,
        telemetry_source=payload.telemetry_source,
    )


@router.post("/synthetic", response_model=TraceIngestResponse)
def generate_synthetic_traces(payload: SyntheticGenerateRequest) -> TraceIngestResponse:
    """Generate isolated synthetic traces for demonstration and testing."""
    return seed_synthetic_traces(
        count=payload.count,
        include_error_trace=payload.include_error_trace,
    )


@router.get("", response_model=List[TraceSummaryOut])
def get_traces(
    status: Optional[str] = Query(default=None),
    telemetry_source: Optional[str] = Query(default=None),
    is_complete: Optional[bool] = Query(default=None),
    service_name: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> List[TraceSummaryOut]:
    """List ingested traces with optional filtering."""
    return list_traces(
        status=status,
        telemetry_source=telemetry_source,
        is_complete=is_complete,
        service_name=service_name,
        limit=limit,
        offset=offset,
    )


@router.get("/{trace_id}", response_model=TraceDetailOut)
def get_trace(trace_id: str) -> TraceDetailOut:
    """Retrieve a specific trace and all of its spans."""
    detail = get_trace_detail(trace_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found")
    return detail
