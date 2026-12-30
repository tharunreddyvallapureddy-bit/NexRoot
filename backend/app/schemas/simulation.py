from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from app.schemas.incident import IncidentAnalysisOut


FaultType = Literal[
    "high_latency",
    "cpu_spike",
    "database_bottleneck",
    "error_injection",
    "dependency_failure",
    "memory_pressure",
]


class FaultInjectionStartRequest(BaseModel):
    target_service: str = Field(..., min_length=1)
    fault_type: FaultType = Field(default="high_latency")
    fault_intensity: float = Field(default=900.0, gt=0.0)
    duration_seconds: int = Field(default=60, ge=5, le=3600)
    scenario_name: str = Field(default="Custom Fault Scenario")


class FaultScenarioOut(BaseModel):
    scenario_id: str
    scenario_name: str
    target_service: str
    fault_type: str
    fault_intensity: float
    duration_seconds: int
    status: str
    started_at: str
    stopped_at: Optional[str] = None
    detected_root_cause: Optional[str] = None
    detection_matched: Optional[bool] = None


class FaultInjectionStatusResponse(BaseModel):
    active_scenario: Optional[FaultScenarioOut] = None
    recent_scenarios: List[FaultScenarioOut] = Field(default_factory=list)
    latest_analysis: Optional[IncidentAnalysisOut] = None


class ReplayRequest(BaseModel):
    scenario_name: str = Field(default="Database Bottleneck")
    service_latencies: Dict[str, float] = Field(
        default_factory=lambda: {
            "database-service": 900.0,
            "payment-service": 40.0,
            "order-service": 50.0,
        }
    )
    error_services: List[str] = Field(default_factory=list)
    reset: bool = Field(default=False)


class ReplayResponse(BaseModel):
    scenario_name: str
    analysis: Optional[IncidentAnalysisOut] = None
    message: str
