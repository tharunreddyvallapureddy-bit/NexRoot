from app.schemas.trace import SpanIn
from app.telemetry.timing import compute_trace_timings, merge_intervals


def test_merge_intervals_overlapping_and_disjoint() -> None:
    intervals = [(100, 400), (200, 600), (700, 900), (850, 950)]
    assert merge_intervals(intervals) == [(100, 600), (700, 950)]


def test_cascading_latency_local_vs_waiting() -> None:
    """Verify Section 6 example:
    Order: 1000ms total, 900ms wait, 100ms local
    Payment: 900ms total, 850ms wait, 50ms local
    Database: 800ms total, 0ms wait, 800ms local
    """
    ms = 1_000_000
    t0 = 1_700_000_000_000_000_000
    spans = [
        SpanIn(
            trace_id="T-casc",
            span_id="order",
            parent_span_id=None,
            service_name="order-service",
            operation_name="CreateOrder",
            start_time_ns=t0,
            end_time_ns=t0 + 1000 * ms,
        ),
        SpanIn(
            trace_id="T-casc",
            span_id="payment",
            parent_span_id="order",
            service_name="payment-service",
            operation_name="Charge",
            start_time_ns=t0 + 50 * ms,
            end_time_ns=t0 + 950 * ms,
        ),
        SpanIn(
            trace_id="T-casc",
            span_id="db",
            parent_span_id="payment",
            service_name="database-service",
            operation_name="Query",
            start_time_ns=t0 + 75 * ms,
            end_time_ns=t0 + 925 * ms,  # 850ms
        ),
    ]
    res = compute_trace_timings(spans)
    assert res["order"].duration_ms == 1000.0
    assert res["order"].waiting_time_ms == 900.0
    assert res["order"].local_processing_ms == 100.0

    assert res["payment"].duration_ms == 900.0
    assert res["payment"].waiting_time_ms == 850.0
    assert res["payment"].local_processing_ms == 50.0

    assert res["db"].duration_ms == 850.0
    assert res["db"].waiting_time_ms == 0.0
    assert res["db"].local_processing_ms == 850.0


def test_overlapping_concurrent_child_spans_not_double_counted() -> None:
    """Two concurrent children [100..600] and [200..700] inside parent [0..1000]
    must yield union waiting time = 600ms (100..700), not 500 + 500 = 1000ms.
    """
    ms = 1_000_000
    t0 = 1_700_000_000_000_000_000
    spans = [
        SpanIn(
            trace_id="T-conc",
            span_id="parent",
            parent_span_id=None,
            service_name="order-service",
            operation_name="CreateOrder",
            start_time_ns=t0,
            end_time_ns=t0 + 1000 * ms,
        ),
        SpanIn(
            trace_id="T-conc",
            span_id="child-1",
            parent_span_id="parent",
            service_name="inventory-service",
            operation_name="CheckStock",
            start_time_ns=t0 + 100 * ms,
            end_time_ns=t0 + 600 * ms,
        ),
        SpanIn(
            trace_id="T-conc",
            span_id="child-2",
            parent_span_id="parent",
            service_name="payment-service",
            operation_name="Charge",
            start_time_ns=t0 + 200 * ms,
            end_time_ns=t0 + 700 * ms,
        ),
    ]
    res = compute_trace_timings(spans)
    assert res["parent"].waiting_time_ms == 600.0
    assert res["parent"].local_processing_ms == 400.0


def test_async_child_span_does_not_block_parent_waiting_time() -> None:
    ms = 1_000_000
    t0 = 1_700_000_000_000_000_000
    spans = [
        SpanIn(
            trace_id="T-async",
            span_id="parent",
            parent_span_id=None,
            service_name="order-service",
            operation_name="CreateOrder",
            start_time_ns=t0,
            end_time_ns=t0 + 200 * ms,
        ),
        SpanIn(
            trace_id="T-async",
            span_id="notif",
            parent_span_id="parent",
            service_name="notification-service",
            operation_name="PublishEmail",
            start_time_ns=t0 + 50 * ms,
            end_time_ns=t0 + 500 * ms,
            attributes={"async": True},
        ),
    ]
    res = compute_trace_timings(spans)
    assert res["parent"].waiting_time_ms == 0.0
    assert res["parent"].local_processing_ms == 200.0
