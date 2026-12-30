from dataclasses import dataclass
from typing import Dict, List, Tuple

from app.schemas.trace import SpanIn


@dataclass(frozen=True)
class SpanTimingResult:
    """Computed timing breakdown for a single span."""

    span_id: str
    duration_ms: float
    local_processing_ms: float
    waiting_time_ms: float
    inferred_waiting_ms: float


def merge_intervals(intervals: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
    """Merge overlapping [start, end] integer intervals and return sorted disjoint intervals."""
    if not intervals:
        return []
    sorted_intervals = sorted(intervals, key=lambda x: (x[0], x[1]))
    merged: List[Tuple[int, int]] = [sorted_intervals[0]]
    for start, end in sorted_intervals[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _ns_to_ms(ns: int) -> float:
    return round(max(0, ns) / 1_000_000.0, 3)


def _is_async_child(span: SpanIn) -> bool:
    """Determine if a child span represents an asynchronous fire-and-forget call."""
    if span.attributes.get("async") is True or span.attributes.get("is_async") is True:
        return True
    if str(span.attributes.get("messaging.operation", "")).lower() in {"publish", "send"}:
        return True
    return False


def compute_trace_timings(spans: List[SpanIn]) -> Dict[str, SpanTimingResult]:
    """Calculate total duration, local processing time, and waiting time for all spans in a trace.

    Local Processing Time = Parent Span Duration - Union of Relevant Child Span Intervals
    Overlapping concurrent child spans are merged so waiting time is never double-counted.
    """
    children_by_parent: Dict[str, List[SpanIn]] = {}
    for span in spans:
        if span.parent_span_id:
            children_by_parent.setdefault(span.parent_span_id, []).append(span)

    results: Dict[str, SpanTimingResult] = {}
    for span in spans:
        total_ns = max(0, span.end_time_ns - span.start_time_ns)
        children = children_by_parent.get(span.span_id, [])

        # Collect synchronous child intervals clipped to [span.start_time_ns, span.end_time_ns]
        relevant_intervals: List[Tuple[int, int]] = []
        for child in children:
            if _is_async_child(child):
                continue
            clipped_start = max(span.start_time_ns, child.start_time_ns)
            clipped_end = min(span.end_time_ns, child.end_time_ns)
            if clipped_end > clipped_start:
                relevant_intervals.append((clipped_start, clipped_end))

        merged = merge_intervals(relevant_intervals)
        observed_waiting_ns = sum(end - start for start, end in merged)
        observed_waiting_ns = min(total_ns, observed_waiting_ns)
        local_ns = max(0, total_ns - observed_waiting_ns)

        # Inferred waiting time: when expected_downstream is declared but child span is missing
        inferred_waiting_ms = 0.0
        expected = span.attributes.get("expected_downstream") or span.attributes.get("peer.service")
        if expected and not children and total_ns > 0:
            # Conservative inference: cannot know exact split without child span,
            # flag that waiting time may exist without fabricating exact local time.
            inferred_waiting_ms = _ns_to_ms(int(total_ns * 0.5))

        results[span.span_id] = SpanTimingResult(
            span_id=span.span_id,
            duration_ms=_ns_to_ms(total_ns),
            local_processing_ms=_ns_to_ms(local_ns),
            waiting_time_ms=_ns_to_ms(observed_waiting_ns),
            inferred_waiting_ms=inferred_waiting_ms,
        )

    return results
