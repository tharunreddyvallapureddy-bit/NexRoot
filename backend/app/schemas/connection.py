from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


ConnectionMethod = Literal["collector", "sdk"]
ConnectionStatus = Literal[
    "waiting_for_telemetry",
    "connected",
    "disconnected",
    "auth_error",
    "incomplete_traces",
    "revoked",
]


class ConnectionCreateRequest(BaseModel):
    connection_name: str = Field(..., min_length=1, max_length=100)
    environment: str = Field(default="production", min_length=1)
    connection_method: ConnectionMethod = Field(default="collector")
    language: Optional[str] = Field(default="python")
    framework: Optional[str] = Field(default="fastapi")
    target_service: Optional[str] = Field(default=None)


class ConnectionOut(BaseModel):
    connection_id: str
    connection_name: str
    environment: str
    connection_method: str
    language: Optional[str] = None
    framework: Optional[str] = None
    target_service: Optional[str] = None
    token_prefix: str
    status: str
    services_discovered: int = 0
    dependencies_discovered: int = 0
    traces_received: int = 0
    spans_received: int = 0
    auth_failures: int = 0
    last_telemetry_at: Optional[str] = None
    created_at: str
    revoked_at: Optional[str] = None


class ConnectionCreateResponse(BaseModel):
    connection: ConnectionOut
    ingestion_token: str  # Returned ONCE at creation; never stored in plaintext
    otlp_http_endpoint: str
    otlp_grpc_endpoint: str


class ConnectionVerifyResponse(BaseModel):
    connection_id: str
    status: str
    verification_state: Literal[
        "waiting_for_telemetry",
        "telemetry_received",
        "connection_verified",
        "authentication_failed",
        "invalid_telemetry",
        "no_data_received",
    ]
    message: str
    services_discovered: int
    dependencies_discovered: int
    traces_received: int
    spans_received: int
    last_telemetry_at: Optional[str] = None
    detected_services: List[str] = Field(default_factory=list)


class ConnectionServiceOut(BaseModel):
    service_name: str
    environment: str
    span_count: int
    last_seen: str


class TelemetryStatusResponse(BaseModel):
    connection_status: str
    active_connections: int
    discovered_services: int
    discovered_dependencies: int
    total_traces_received: int
    last_telemetry_received: Optional[str] = None


class RecentTelemetryItem(BaseModel):
    trace_id: str
    root_service: Optional[str] = None
    root_operation: Optional[str] = None
    span_count: int
    duration_ms: float
    status: str
    is_complete: bool
    telemetry_source: str
    created_at: str
