from fastapi import APIRouter, Depends, HTTPException

from app.core.auth import OrgContext, require_active_subscription, require_permission
from app.core.config import settings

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


def _ensure_demo_mode(ctx: OrgContext) -> None:
    if settings.mode != "demo" and not ctx.is_demo_org:
        raise HTTPException(
            status_code=403,
            detail="Fault Injection Lab is only available for demo accounts.",
        )


@router.post("/fault-injection/start", response_model=FaultInjectionStatusResponse)
def api_fault_start(
    payload: FaultInjectionStartRequest,
    ctx: OrgContext = Depends(require_permission("simulations:run")),
) -> FaultInjectionStatusResponse:
    _ensure_demo_mode(ctx)
    return start_fault_injection(payload, organization_id=ctx.organization_id)


@router.post("/fault-injection/stop", response_model=FaultInjectionStatusResponse)
def api_fault_stop(
    ctx: OrgContext = Depends(require_permission("simulations:run")),
) -> FaultInjectionStatusResponse:
    _ensure_demo_mode(ctx)
    return stop_fault_injection(organization_id=ctx.organization_id)


@router.post("/fault-injection/reset", response_model=FaultInjectionStatusResponse)
def api_fault_reset(
    ctx: OrgContext = Depends(require_permission("simulations:run")),
) -> FaultInjectionStatusResponse:
    _ensure_demo_mode(ctx)
    return reset_fault_injection(organization_id=ctx.organization_id)


@router.get("/fault-injection/status", response_model=FaultInjectionStatusResponse)
def api_fault_status(
    ctx: OrgContext = Depends(require_active_subscription),
) -> FaultInjectionStatusResponse:
    _ensure_demo_mode(ctx)
    return get_fault_injection_status(organization_id=ctx.organization_id)


@router.post("/incidents/replay", response_model=ReplayResponse)
def api_incident_replay(
    payload: ReplayRequest,
    ctx: OrgContext = Depends(require_permission("simulations:run")),
) -> ReplayResponse:
    _ensure_demo_mode(ctx)
    return execute_incident_replay(payload, organization_id=ctx.organization_id)
