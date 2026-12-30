from typing import List, Optional
from pydantic import BaseModel, Field


class RootCauseCandidateOut(BaseModel):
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
    error_onset_at: Optional[str] = None
    evidence: List[str] = Field(default_factory=list)
    summary_text: str


class IncidentOut(BaseModel):
    incident_id: str
    title: str
    severity: str
    status: str
    started_at: str
    resolved_at: Optional[str] = None
    affected_services: List[str] = Field(default_factory=list)
    primary_root_cause: Optional[str] = None
    top_three_candidates: List[str] = Field(default_factory=list)
    overall_latency_increase_pct: float
    error_count: int
    trace_completeness_score: float
    is_inconclusive: bool
    telemetry_source: str


class IncidentAnalysisOut(BaseModel):
    incident: IncidentOut
    candidates: List[RootCauseCandidateOut]
    investigation_summary: str
    incomplete_trace_warnings: List[str] = Field(default_factory=list)


class TimelineEventOut(BaseModel):
    id: int
    incident_id: Optional[str] = None
    service_name: str
    event_type: str
    timestamp: str
    observed_value: float
    baseline_value: float
    z_score: float
    severity: str
    is_earliest: bool = False
    details: dict = Field(default_factory=dict)
