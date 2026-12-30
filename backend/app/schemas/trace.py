from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


TelemetrySource = Literal["real", "synthetic", "fault_injection", "replay"]
SpanStatus = Literal["ok", "error", "unset"]


class SpanIn(BaseModel):
    """OpenTelemetry-compatible incoming span."""

    trace_id: str = Field(..., min_length=1, description="Distributed trace identifier")
    span_id: str = Field(..., min_length=1, description="Unique span identifier")
    parent_span_id: Optional[str] = Field(default=None, description="Parent span ID, None for root span")
    service_name: str = Field(..., description="Originating microservice name")
    operation_name: str = Field(..., min_length=1, description="Operation or endpoint name")
    start_time_ns: int = Field(..., ge=0, description="Start timestamp in nanoseconds")
    end_time_ns: int = Field(..., ge=0, description="End timestamp in nanoseconds")
    status: SpanStatus = Field(default="ok", description="Span execution status")
    error_message: Optional[str] = Field(default=None, description="Error details if status is error")
    attributes: Dict[str, Any] = Field(default_factory=dict, description="OpenTelemetry span attributes")

    @field_validator("service_name")
    @classmethod
    def strip_service_name(cls, v: str) -> str:
        return v.strip()


class TraceIngestRequest(BaseModel):
    """Batch trace ingestion payload."""

    spans: List[SpanIn] = Field(..., min_length=1, description="List of OpenTelemetry-compatible spans")
    telemetry_source: TelemetrySource = Field(
        default="real",
        description="Origin of telemetry: real, synthetic, fault_injection, or replay",
    )


class TraceValidationResult(BaseModel):
    """Result of validating and reconstructing a single trace."""

    trace_id: str
    is_complete: bool
    completeness_score: float
    missing_span_notes: List[str] = Field(default_factory=list)
    has_root_span: bool
    missing_parent_ids: List[str] = Field(default_factory=list)
    timestamp_anomalies: List[str] = Field(default_factory=list)


class TraceIngestSummary(BaseModel):
    """Per-trace summary returned after ingestion."""

    trace_id: str
    span_count: int
    error_count: int
    duration_ms: float
    status: str
    is_complete: bool
    completeness_score: float
    missing_span_notes: List[str] = Field(default_factory=list)


class TraceIngestResponse(BaseModel):
    """Response for POST /api/traces/ingest."""

    ingested_traces: int
    ingested_spans: int
    telemetry_source: TelemetrySource
    traces: List[TraceIngestSummary]


class SpanOut(BaseModel):
    """Stored span representation."""

    span_id: str
    trace_id: str
    parent_span_id: Optional[str]
    service_name: str
    operation_name: str
    start_time_ns: int
    end_time_ns: int
    duration_ms: float
    local_processing_ms: float
    waiting_time_ms: float
    inferred_waiting_ms: float
    status: str
    error_message: Optional[str]
    attributes: Dict[str, Any] = Field(default_factory=dict)
    telemetry_source: str


class TraceSummaryOut(BaseModel):
    """Trace list item representation."""

    trace_id: str
    root_service: Optional[str]
    root_operation: Optional[str]
    start_time_ns: int
    end_time_ns: int
    duration_ms: float
    span_count: int
    error_count: int
    status: str
    is_complete: bool
    completeness_score: float
    missing_span_notes: Optional[str]
    telemetry_source: str
    created_at: str


class TraceDetailOut(TraceSummaryOut):
    """Detailed trace view including ordered spans."""

    spans: List[SpanOut] = Field(default_factory=list)


class SyntheticGenerateRequest(BaseModel):
    """Request to generate synthetic baseline traces."""

    count: int = Field(default=5, ge=1, le=100)
    include_error_trace: bool = Field(default=False)
