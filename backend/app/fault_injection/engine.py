import time
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from app.anomaly.detector import update_historical_baselines
from app.core.config import settings
from app.database.db import db_session
from app.root_cause.pipeline import run_root_cause_pipeline
from app.schemas.incident import IncidentAnalysisOut
from app.schemas.simulation import (
    FaultInjectionStartRequest,
    FaultInjectionStatusResponse,
    FaultScenarioOut,
)
from app.schemas.trace import SpanIn
from app.telemetry.processor import ingest_spans
from app.telemetry.synthetic import seed_synthetic_traces


def _ms(val: float) -> int:
    return int(val * 1_000_000)


def ensure_baseline_history(
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> None:
    """Ensure sufficient baseline samples exist before running fault injection or replay."""
    with db_session(db_path) as conn:
        row = conn.execute(
            "SELECT MIN(sample_count) AS min_c, COUNT(*) AS cnt FROM historical_baselines WHERE organization_id = ?",
            (organization_id,),
        ).fetchone()
        has_enough = (
            row is not None
            and row["cnt"] >= 5
            and (row["min_c"] or 0) >= settings.min_baseline_samples
        )
    if not has_enough:
        seed_synthetic_traces(
            count=settings.min_baseline_samples + 2,
            organization_id=organization_id,
            db_path=db_path,
        )
        update_historical_baselines(organization_id=organization_id, db_path=db_path)


def build_cascading_trace(
    local_ms: Dict[str, float],
    error_services: Optional[List[str]] = None,
    cpu_overrides: Optional[Dict[str, float]] = None,
    mem_overrides: Optional[Dict[str, float]] = None,
    base_time_ns: Optional[int] = None,
) -> List[SpanIn]:
    """Construct a complete distributed trace where parent spans accurately wait on child spans."""
    t0 = base_time_ns or time.time_ns()
    trace_id = f"tr-{uuid.uuid4().hex[:12]}"
    err_set = set(error_services or [])
    cpus = cpu_overrides or {}
    mems = mem_overrides or {}

    def loc(svc: str, default: float) -> float:
        return max(1.0, float(local_ms.get(svc, default)))

    # Bottom-up timing so parent duration = parent_local + child_duration
    auth_local = loc("auth-service", 16.0)
    inv_local = loc("inventory-service", 12.0)
    db_local = loc("database-service", 35.0)
    pay_local = loc("payment-service", 18.0)
    notif_local = loc("notification-service", 14.0)
    order_local = loc("order-service", 20.0)
    gw_local = loc("api-gateway", 10.0)

    # Auth call
    auth_start = t0 + _ms(gw_local * 0.3)
    auth_end = auth_start + _ms(auth_local)

    # Order call starts after auth
    order_start = auth_end + _ms(2.0)
    inv_start = order_start + _ms(order_local * 0.25)
    inv_db_start = inv_start + _ms(inv_local * 0.5)
    inv_db_end = inv_db_start + _ms(30.0)  # inventory DB read stays normal unless db-service is slow
    if "database-service" in local_ms and local_ms["database-service"] > 100.0:
        inv_db_end = inv_db_start + _ms(db_local)
    inv_end = inv_db_end + _ms(inv_local * 0.5)

    # Payment call starts after inventory
    pay_start = inv_end + _ms(order_local * 0.25)
    pay_db_start = pay_start + _ms(pay_local * 0.5)
    pay_db_end = pay_db_start + _ms(db_local)
    pay_end = pay_db_end + _ms(pay_local * 0.5)

    # Notification async
    notif_start = pay_end + _ms(2.0)
    notif_end = notif_start + _ms(notif_local)

    order_end = pay_end + _ms(order_local * 0.5)
    gw_end = order_end + _ms(gw_local * 0.7)

    def _attrs(svc: str) -> dict:
        d = {}
        if svc in cpus:
            d["system.cpu.utilization"] = cpus[svc]
        if svc in mems:
            d["system.memory.utilization"] = mems[svc]
        return d

    def _status(svc: str, downstream_failed: bool = False) -> tuple[str, Optional[str]]:
        if svc in err_set:
            return "error", f"Injected failure in {svc}"
        if downstream_failed:
            return "error", "Downstream dependency error"
        return "ok", None

    db_failed = "database-service" in err_set
    pay_failed = ("payment-service" in err_set) or db_failed
    inv_failed = ("inventory-service" in err_set) or db_failed
    ord_failed = ("order-service" in err_set) or pay_failed or inv_failed
    gw_failed = ("api-gateway" in err_set) or ord_failed or ("auth-service" in err_set)

    gw_id = f"sp-{uuid.uuid4().hex[:8]}"
    auth_id = f"sp-{uuid.uuid4().hex[:8]}"
    ord_id = f"sp-{uuid.uuid4().hex[:8]}"
    inv_id = f"sp-{uuid.uuid4().hex[:8]}"
    inv_db_id = f"sp-{uuid.uuid4().hex[:8]}"
    pay_id = f"sp-{uuid.uuid4().hex[:8]}"
    pay_db_id = f"sp-{uuid.uuid4().hex[:8]}"
    notif_id = f"sp-{uuid.uuid4().hex[:8]}"

    specs = [
        (gw_id, None, "api-gateway", "POST /api/v1/orders", t0, gw_end, gw_failed, False),
        (auth_id, gw_id, "auth-service", "VerifyJWT", auth_start, auth_end, "auth-service" in err_set, False),
        (ord_id, gw_id, "order-service", "CreateOrder", order_start, order_end, ord_failed, False),
        (inv_id, ord_id, "inventory-service", "ReserveStock", inv_start, inv_end, inv_failed, False),
        (inv_db_id, inv_id, "database-service", "UPDATE inventory_items", inv_db_start, inv_db_end, db_failed, False),
        (pay_id, ord_id, "payment-service", "ChargeCard", pay_start, pay_end, pay_failed, False),
        (pay_db_id, pay_id, "database-service", "INSERT payments", pay_db_start, pay_db_end, db_failed, False),
        (notif_id, ord_id, "notification-service", "SendOrderConfirmation", notif_start, notif_end, "notification-service" in err_set, True),
    ]

    spans: List[SpanIn] = []
    for sid, pid, svc, op, st, en, is_err, is_async in specs:
        status_str, err_msg = _status(svc, is_err and svc not in err_set)
        attrs = _attrs(svc)
        if is_async:
            attrs["async"] = True
        spans.append(
            SpanIn(
                trace_id=trace_id,
                span_id=sid,
                parent_span_id=pid,
                service_name=svc,
                operation_name=op,
                start_time_ns=st,
                end_time_ns=en,
                status=status_str,
                error_message=err_msg,
                attributes=attrs,
            )
        )
    return spans


def start_fault_injection(
    req: FaultInjectionStartRequest,
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> FaultInjectionStatusResponse:
    """Inject a controlled fault, generate telemetry, and run independent root-cause detection."""
    ensure_baseline_history(organization_id=organization_id, db_path=db_path)

    scenario_id = f"FI-{uuid.uuid4().hex[:6].upper()}"
    now_iso = datetime.now(timezone.utc).isoformat()

    # Stop any currently active scenario
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE fault_injection_scenarios
            SET status = 'stopped', stopped_at = ?
            WHERE organization_id = ? AND status = 'active'
            """,
            (now_iso, organization_id),
        )
        conn.execute(
            """
            INSERT INTO fault_injection_scenarios (
                scenario_id, organization_id, scenario_name, target_service, fault_type,
                fault_intensity, duration_seconds, status, started_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?)
            """,
            (
                scenario_id,
                organization_id,
                req.scenario_name,
                req.target_service,
                req.fault_type,
                req.fault_intensity,
                req.duration_seconds,
                now_iso,
            ),
        )

    # Translate fault configuration into realistic service behavior
    local_ms: Dict[str, float] = {}
    error_services: List[str] = []
    cpu_overrides: Dict[str, float] = {}
    mem_overrides: Dict[str, float] = {}

    if req.fault_type in {"high_latency", "database_bottleneck"}:
        local_ms[req.target_service] = req.fault_intensity
    elif req.fault_type == "cpu_spike":
        local_ms[req.target_service] = max(req.fault_intensity, 450.0)
        cpu_overrides[req.target_service] = min(99.0, max(85.0, req.fault_intensity / 10.0))
    elif req.fault_type == "memory_pressure":
        local_ms[req.target_service] = max(req.fault_intensity, 350.0)
        mem_overrides[req.target_service] = min(98.0, max(82.0, req.fault_intensity / 10.0))
    elif req.fault_type in {"error_injection", "dependency_failure"}:
        local_ms[req.target_service] = max(req.fault_intensity, 250.0)
        error_services.append(req.target_service)

    # Generate 2 fault traces so latest metrics reflect the fault
    all_spans: List[SpanIn] = []
    t_base = time.time_ns()
    for i in range(2):
        all_spans.extend(
            build_cascading_trace(
                local_ms=local_ms,
                error_services=error_services,
                cpu_overrides=cpu_overrides,
                mem_overrides=mem_overrides,
                base_time_ns=t_base + i * _ms(1000),
            )
        )

    ingest_spans(
        all_spans,
        telemetry_source="fault_injection",
        organization_id=organization_id,
        db_path=db_path,
    )

    # IMPORTANT: Do NOT pass req.target_service to run_root_cause_pipeline!
    analysis: Optional[IncidentAnalysisOut] = run_root_cause_pipeline(
        telemetry_source="fault_injection",
        title_prefix=f"Fault Lab ({req.fault_type})",
        organization_id=organization_id,
        db_path=db_path,
    )

    detected_rc = analysis.incident.primary_root_cause if analysis else None
    matched = (detected_rc == req.target_service) if detected_rc else False

    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE fault_injection_scenarios
            SET detected_root_cause = ?, detection_matched = ?
            WHERE scenario_id = ?
            """,
            (detected_rc, 1 if matched else 0, scenario_id),
        )

    status_resp = get_fault_injection_status(organization_id=organization_id, db_path=db_path)
    status_resp.latest_analysis = analysis
    return status_resp


def stop_fault_injection(
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> FaultInjectionStatusResponse:
    """Stop active fault injection and emit a healthy recovery trace."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE fault_injection_scenarios
            SET status = 'stopped', stopped_at = ?
            WHERE organization_id = ? AND status = 'active'
            """,
            (now_iso, organization_id),
        )
        conn.execute(
            "UPDATE incidents SET status = 'resolved', resolved_at = ? WHERE organization_id = ? AND status = 'open' AND telemetry_source = 'fault_injection'",
            (now_iso, organization_id),
        )

    # Emit normal trace to restore service metrics
    seed_synthetic_traces(
        count=1,
        include_error_trace=False,
        organization_id=organization_id,
        db_path=db_path,
    )
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE services SET health_status = 'healthy', anomaly_status = 'normal', updated_at = datetime('now') WHERE organization_id = ?",
            (organization_id,),
        )
    return get_fault_injection_status(organization_id=organization_id, db_path=db_path)


def reset_fault_injection(
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> FaultInjectionStatusResponse:
    """Reset fault injection state and restore clean baseline health."""
    resp = stop_fault_injection(organization_id=organization_id, db_path=db_path)
    update_historical_baselines(
        telemetry_source="synthetic",
        organization_id=organization_id,
        db_path=db_path,
    )
    return resp


def get_fault_injection_status(
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> FaultInjectionStatusResponse:
    """Return active and recent fault injection scenarios."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM fault_injection_scenarios WHERE organization_id = ? ORDER BY started_at DESC LIMIT 10",
            (organization_id,),
        ).fetchall()

    scenarios = [
        FaultScenarioOut(
            scenario_id=r["scenario_id"],
            scenario_name=r["scenario_name"],
            target_service=r["target_service"],
            fault_type=r["fault_type"],
            fault_intensity=r["fault_intensity"],
            duration_seconds=r["duration_seconds"],
            status=r["status"],
            started_at=r["started_at"],
            stopped_at=r["stopped_at"],
            detected_root_cause=r["detected_root_cause"],
            detection_matched=(
                bool(r["detection_matched"]) if r["detection_matched"] is not None else None
            ),
        )
        for r in rows
    ]
    active = next((s for s in scenarios if s.status == "active"), None)
    return FaultInjectionStatusResponse(
        active_scenario=active,
        recent_scenarios=scenarios,
        latest_analysis=None,
    )
