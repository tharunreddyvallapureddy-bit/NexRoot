from typing import Dict, List, Set

from app.schemas.trace import SpanIn, TraceValidationResult

# Allow up to 5 ms of clock skew between parent and child spans across hosts
CLOCK_SKEW_TOLERANCE_NS = 5_000_000


def _detect_cycle(span_id: str, parent_map: Dict[str, str | None]) -> bool:
    """Return True if following parent_span_id from span_id forms a cycle."""
    visited: Set[str] = set()
    current: str | None = span_id
    while current is not None:
        if current in visited:
            return True
        visited.add(current)
        current = parent_map.get(current)
    return False


def validate_trace_spans(trace_id: str, spans: List[SpanIn]) -> TraceValidationResult:
    """Validate spans belonging to a single trace and detect incompleteness.

    Checks:
    - Missing root span (no span with parent_span_id=None)
    - Missing parent spans (referenced parent_span_id absent from trace)
    - Broken relationships (self-reference or cycles)
    - Missing service information (empty or 'unknown' service_name)
    - Inconsistent timestamps (end < start, or child outside parent bounds)
    - Missing expected child spans (via attributes['expected_downstream'])
    """
    span_map: Dict[str, SpanIn] = {s.span_id: s for s in spans}
    parent_map: Dict[str, str | None] = {s.span_id: s.parent_span_id for s in spans}

    notes: List[str] = []
    missing_parent_ids: List[str] = []
    timestamp_anomalies: List[str] = []
    penalties = 0.0

    root_spans = [s for s in spans if s.parent_span_id is None]
    has_root_span = len(root_spans) > 0
    if not has_root_span:
        notes.append(f"Trace {trace_id} is incomplete. Root span is missing.")
        penalties += 0.25

    # Check missing parents, cycles, and missing service names
    seen_missing_parents: Set[str] = set()
    for span in spans:
        if not span.service_name or span.service_name.lower() == "unknown":
            notes.append(
                f"Span {span.span_id} in trace {trace_id} is missing service_name information."
            )
            penalties += 0.15

        if span.parent_span_id is not None:
            if span.parent_span_id == span.span_id:
                notes.append(
                    f"Broken span relationship: span {span.span_id} references itself as parent."
                )
                penalties += 0.20
            elif span.parent_span_id not in span_map:
                if span.parent_span_id not in seen_missing_parents:
                    seen_missing_parents.add(span.parent_span_id)
                    missing_parent_ids.append(span.parent_span_id)
            elif _detect_cycle(span.span_id, parent_map):
                notes.append(
                    f"Broken span relationship: cycle detected involving span {span.span_id}."
                )
                penalties += 0.20

        # Timestamp sanity: end >= start
        if span.end_time_ns < span.start_time_ns:
            msg = (
                f"Inconsistent timestamps in span {span.span_id} ({span.service_name}): "
                f"end_time_ns ({span.end_time_ns}) < start_time_ns ({span.start_time_ns})."
            )
            timestamp_anomalies.append(msg)
            notes.append(msg)
            penalties += 0.20

        # Child within parent time bounds (with clock skew tolerance)
        if span.parent_span_id and span.parent_span_id in span_map:
            parent = span_map[span.parent_span_id]
            if span.start_time_ns < parent.start_time_ns - CLOCK_SKEW_TOLERANCE_NS:
                msg = (
                    f"Inconsistent timestamps: child span {span.span_id} ({span.service_name}) "
                    f"starts before parent span {parent.span_id} ({parent.service_name})."
                )
                timestamp_anomalies.append(msg)
                notes.append(msg)
                penalties += 0.10
            if span.end_time_ns > parent.end_time_ns + CLOCK_SKEW_TOLERANCE_NS:
                msg = (
                    f"Inconsistent timestamps: child span {span.span_id} ({span.service_name}) "
                    f"ends after parent span {parent.span_id} ({parent.service_name})."
                )
                timestamp_anomalies.append(msg)
                notes.append(msg)
                penalties += 0.10

    if missing_parent_ids:
        notes.append(
            f"Trace {trace_id} is incomplete. Missing parent span(s): {', '.join(missing_parent_ids)}. "
            "Root-cause diagnosis is limited."
        )
        penalties += min(0.40, 0.20 * len(missing_parent_ids))

    # Check expected downstream calls declared in span attributes
    children_by_parent: Dict[str, List[SpanIn]] = {}
    for span in spans:
        if span.parent_span_id:
            children_by_parent.setdefault(span.parent_span_id, []).append(span)

    for span in spans:
        expected = span.attributes.get("expected_downstream") or span.attributes.get("peer.service")
        if expected:
            expected_list = [expected] if isinstance(expected, str) else list(expected)
            child_services = {c.service_name for c in children_by_parent.get(span.span_id, [])}
            for target_svc in expected_list:
                if target_svc not in child_services:
                    notes.append(
                        f"Trace {trace_id} is incomplete. {target_svc} span information is unavailable "
                        f"(expected downstream of {span.service_name}). Root-cause diagnosis is limited."
                    )
                    penalties += 0.20

    completeness_score = round(max(0.0, 1.0 - penalties), 3)
    is_complete = (
        has_root_span
        and len(missing_parent_ids) == 0
        and len(timestamp_anomalies) == 0
        and len(notes) == 0
    )

    return TraceValidationResult(
        trace_id=trace_id,
        is_complete=is_complete,
        completeness_score=completeness_score,
        missing_span_notes=notes,
        has_root_span=has_root_span,
        missing_parent_ids=missing_parent_ids,
        timestamp_anomalies=timestamp_anomalies,
    )
