import random
import time
import uuid
from typing import List, Optional

from app.schemas.trace import SpanIn, TraceIngestResponse
from app.telemetry.processor import ingest_spans


def _ms(val: float) -> int:
    return int(val * 1_000_000)


def generate_normal_trace(base_time_ns: Optional[int] = None) -> List[SpanIn]:
    """Generate a realistic healthy distributed trace across NexRoot's microservices.

    Topology:
      api-gateway -> auth-service
      api-gateway -> order-service -> inventory-service -> database-service
                                   -> payment-service   -> database-service
                                   -> notification-service
    """
    t0 = base_time_ns or time.time_ns()
    trace_id = f"tr-{uuid.uuid4().hex[:12]}"

    gw_id = f"sp-{uuid.uuid4().hex[:8]}"
    auth_id = f"sp-{uuid.uuid4().hex[:8]}"
    order_id = f"sp-{uuid.uuid4().hex[:8]}"
    inv_id = f"sp-{uuid.uuid4().hex[:8]}"
    inv_db_id = f"sp-{uuid.uuid4().hex[:8]}"
    pay_id = f"sp-{uuid.uuid4().hex[:8]}"
    pay_db_id = f"sp-{uuid.uuid4().hex[:8]}"
    notif_id = f"sp-{uuid.uuid4().hex[:8]}"

    auth_dur = random.uniform(12.0, 22.0)
    inv_db_dur = random.uniform(18.0, 32.0)
    inv_dur = inv_db_dur + random.uniform(8.0, 15.0)
    pay_db_dur = random.uniform(25.0, 45.0)
    pay_dur = pay_db_dur + random.uniform(12.0, 20.0)
    notif_dur = random.uniform(10.0, 20.0)

    # Order calls inventory, then payment, and fires notification overlapping slightly with payment tail
    auth_start = t0 + _ms(5)
    auth_end = auth_start + _ms(auth_dur)

    order_start = auth_end + _ms(4)
    inv_start = order_start + _ms(6)
    inv_db_start = inv_start + _ms(4)
    inv_db_end = inv_db_start + _ms(inv_db_dur)
    inv_end = inv_db_end + _ms(4)

    pay_start = inv_end + _ms(5)
    pay_db_start = pay_start + _ms(6)
    pay_db_end = pay_db_start + _ms(pay_db_dur)
    pay_end = pay_db_end + _ms(6)

    notif_start = pay_start + _ms(10)
    notif_end = notif_start + _ms(notif_dur)

    order_end = max(pay_end, notif_end) + _ms(8)
    gw_end = order_end + _ms(6)

    return [
        SpanIn(
            trace_id=trace_id,
            span_id=gw_id,
            parent_span_id=None,
            service_name="api-gateway",
            operation_name="POST /api/v1/orders",
            start_time_ns=t0,
            end_time_ns=gw_end,
            status="ok",
            attributes={"http.method": "POST", "http.status_code": 200},
        ),
        SpanIn(
            trace_id=trace_id,
            span_id=auth_id,
            parent_span_id=gw_id,
            service_name="auth-service",
            operation_name="VerifyJWT",
            start_time_ns=auth_start,
            end_time_ns=auth_end,
            status="ok",
        ),
        SpanIn(
            trace_id=trace_id,
            span_id=order_id,
            parent_span_id=gw_id,
            service_name="order-service",
            operation_name="CreateOrder",
            start_time_ns=order_start,
            end_time_ns=order_end,
            status="ok",
        ),
        SpanIn(
            trace_id=trace_id,
            span_id=inv_id,
            parent_span_id=order_id,
            service_name="inventory-service",
            operation_name="ReserveStock",
            start_time_ns=inv_start,
            end_time_ns=inv_end,
            status="ok",
        ),
        SpanIn(
            trace_id=trace_id,
            span_id=inv_db_id,
            parent_span_id=inv_id,
            service_name="database-service",
            operation_name="UPDATE inventory_items",
            start_time_ns=inv_db_start,
            end_time_ns=inv_db_end,
            status="ok",
            attributes={"db.system": "postgresql"},
        ),
        SpanIn(
            trace_id=trace_id,
            span_id=pay_id,
            parent_span_id=order_id,
            service_name="payment-service",
            operation_name="ChargeCard",
            start_time_ns=pay_start,
            end_time_ns=pay_end,
            status="ok",
        ),
        SpanIn(
            trace_id=trace_id,
            span_id=pay_db_id,
            parent_span_id=pay_id,
            service_name="database-service",
            operation_name="INSERT payments",
            start_time_ns=pay_db_start,
            end_time_ns=pay_db_end,
            status="ok",
            attributes={"db.system": "postgresql"},
        ),
        SpanIn(
            trace_id=trace_id,
            span_id=notif_id,
            parent_span_id=order_id,
            service_name="notification-service",
            operation_name="SendOrderConfirmation",
            start_time_ns=notif_start,
            end_time_ns=notif_end,
            status="ok",
        ),
    ]


def generate_error_trace(base_time_ns: Optional[int] = None) -> List[SpanIn]:
    """Generate a synthetic trace with a downstream database error."""
    spans = generate_normal_trace(base_time_ns)
    for s in spans:
        if s.service_name == "database-service" and "INSERT" in s.operation_name:
            s.status = "error"
            s.error_message = "Lock wait timeout exceeded on payments table"
        elif s.service_name in {"payment-service", "order-service", "api-gateway"}:
            s.status = "error"
            s.error_message = "Downstream dependency error"
    return spans


def seed_synthetic_traces(
    count: int = 5,
    include_error_trace: bool = False,
    organization_id: str = "DEFAULT",
    db_path: Optional[str] = None,
) -> TraceIngestResponse:
    """Generate and ingest synthetic traces marked with telemetry_source='synthetic'."""
    all_spans: List[SpanIn] = []
    now_ns = time.time_ns()
    for i in range(count):
        t_ns = now_ns - _ms((count - i) * 1000)
        if include_error_trace and i == count - 1:
            all_spans.extend(generate_error_trace(t_ns))
        else:
            all_spans.extend(generate_normal_trace(t_ns))

    return ingest_spans(
        all_spans,
        telemetry_source="synthetic",
        organization_id=organization_id,
        db_path=db_path,
    )
