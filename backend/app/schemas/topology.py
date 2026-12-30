from typing import List, Optional
from pydantic import BaseModel, Field


class ServiceOut(BaseModel):
    name: str
    display_name: str
    environment: str
    health_status: str
    anomaly_status: str
    avg_response_time_ms: float
    avg_local_processing_ms: float
    avg_waiting_time_ms: float
    error_rate: float
    cpu_usage: Optional[float] = None
    memory_usage: Optional[float] = None
    last_seen_at: Optional[str] = None
    upstream_services: List[str] = Field(default_factory=list)
    downstream_services: List[str] = Field(default_factory=list)


class TopologyNode(BaseModel):
    id: str
    service_name: str
    display_name: str
    health_status: str
    anomaly_status: str
    response_time_ms: float
    local_processing_ms: float
    waiting_time_ms: float
    error_rate: float
    cpu_usage: Optional[float] = None
    memory_usage: Optional[float] = None
    is_root_cause: bool = False
    is_affected: bool = False
    upstream_services: List[str] = Field(default_factory=list)
    downstream_services: List[str] = Field(default_factory=list)
    position: dict = Field(default_factory=dict)


class TopologyEdge(BaseModel):
    id: str
    source: str
    target: str
    call_count: int
    error_count: int
    avg_latency_ms: float
    is_affected_path: bool = False


class TopologyResponse(BaseModel):
    nodes: List[TopologyNode]
    edges: List[TopologyEdge]
    root_cause_service: Optional[str] = None
    affected_services: List[str] = Field(default_factory=list)


class ServiceMetricPoint(BaseModel):
    service_name: str
    timestamp: str
    response_time_ms: float
    local_processing_ms: float
    waiting_time_ms: float
    error_rate: float
    request_count: int
    cpu_usage: Optional[float] = None
    memory_usage: Optional[float] = None
    telemetry_source: str


class BaselineSummary(BaseModel):
    service_name: str
    sample_count: int
    mean_local_ms: float
    std_local_ms: float
    median_local_ms: float
    p95_local_ms: float
    p99_local_ms: float
    mean_response_ms: float
    std_response_ms: float
    mean_waiting_ms: float
    mean_error_rate: float


class MetricsResponse(BaseModel):
    metrics: List[ServiceMetricPoint]
    baselines: List[BaselineSummary]


class OverviewIncidentItem(BaseModel):
    incident_id: str
    title: str
    severity: str
    status: str
    started_at: str
    primary_root_cause: Optional[str] = None
    affected_services: List[str] = Field(default_factory=list)


class OverviewResponse(BaseModel):
    total_services: int
    healthy_services: int
    degraded_services: int
    critical_services: int
    active_incidents: int
    avg_response_time_ms: float
    services: List[ServiceOut]
    recent_incidents: List[OverviewIncidentItem]
