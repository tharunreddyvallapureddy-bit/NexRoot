from fastapi import APIRouter

from app.fault_injection.engine import (
    get_fault_injection_status,
    reset_fault_injection,
    start_fault_injection,
    stop_fault_injection,
)
from app.replay.engine import execute_incident_replay
from app.schemas.simulation import (
    FaultInjectionStartRequest,
    FaultInjectionStatusResponse,
    ReplayRequest,
    ReplayResponse,
)

router = APIRouter(tags=["Fault Injection & Incident Replay"])


@router.post("/fault-injection/start", response_model=FaultInjectionStatusResponse)
def api_fault_start(payload: FaultInjectionStartRequest) -> FaultInjectionStatusResponse:
    return start_fault_injection(payload)


@router.post("/fault-injection/stop", response_model=FaultInjectionStatusResponse)
def api_fault_stop() -> FaultInjectionStatusResponse:
    return stop_fault_injection()


@router.post("/fault-injection/reset", response_model=FaultInjectionStatusResponse)
def api_fault_reset() -> FaultInjectionStatusResponse:
    return reset_fault_injection()


@router.get("/fault-injection/status", response_model=FaultInjectionStatusResponse)
def api_fault_status() -> FaultInjectionStatusResponse:
    return get_fault_injection_status()


@router.post("/incidents/replay", response_model=ReplayResponse)
def api_incident_replay(payload: ReplayRequest) -> ReplayResponse:
    return execute_incident_replay(payload)
