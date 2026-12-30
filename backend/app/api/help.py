from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.database.db import db_session
from app.root_cause.pipeline import get_incident_analysis, list_incidents

router = APIRouter(prefix="/help", tags=["Help AI ChatBot"])


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)


class ChatResponse(BaseModel):
    reply: str
    suggestions: list[str] = Field(default_factory=list)


@router.post("/chat", response_model=ChatResponse)
def help_chat(payload: ChatRequest) -> ChatResponse:
    """Context-aware NexRoot assistant grounded in live SQLite telemetry and platform docs."""
    q = payload.message.lower().strip()

    with db_session() as conn:
        svc_count = conn.execute("SELECT COUNT(*) AS c FROM services").fetchone()["c"]
        trace_count = conn.execute("SELECT COUNT(*) AS c FROM traces").fetchone()["c"]
        open_inc = conn.execute("SELECT COUNT(*) AS c FROM incidents WHERE status = 'open'").fetchone()["c"]
        critical_svcs = [
            r["name"]
            for r in conn.execute("SELECT name FROM services WHERE health_status = 'critical'").fetchall()
        ]

    incidents = list_incidents()
    latest_inc = incidents[0] if incidents else None

    if any(k in q for k in ["status", "health", "current", "incident", "wrong", "slow", "root cause"]):
        if latest_inc:
            analysis = get_incident_analysis(latest_inc.incident_id)
            top = analysis.candidates[0] if analysis and analysis.candidates else None
            rc_name = latest_inc.primary_root_cause or "Inconclusive"
            score_txt = f" (Score: {top.total_score:.1f} pts)" if top else ""
            reply = (
                f"Live System Snapshot: {svc_count} services, {trace_count} traces, {open_inc} open incident(s).\n\n"
                f"Latest Incident: {latest_inc.incident_id} ({latest_inc.severity.upper()})\n"
                f"Primary Suspected Root Cause: {rc_name}{score_txt}\n"
            )
            if top:
                reply += (
                    f"- Local Processing: {top.current_local_ms:.1f} ms (Baseline: {top.baseline_local_ms:.1f} ms)\n"
                    f"- Downstream Waiting: {top.current_waiting_ms:.1f} ms\n"
                )
            reply += "\nOpen 'Root Cause Analysis' in the sidebar to inspect the Top-3 candidates and full AI Investigation Summary."
        else:
            reply = (
                f"Live System Snapshot: {svc_count} services, {trace_count} traces, and 0 open incidents.\n"
                f"Critical services: {', '.join(critical_svcs) if critical_svcs else 'None'}.\n\n"
                "Tip: Go to 'Overview' and click 'Seed Synthetic Baseline', then test 'Fault Injection Lab' or 'Interactive Incident Replay' on the Root Cause Analysis page."
            )
        return ChatResponse(
            reply=reply,
            suggestions=[
                "How does local vs waiting time work?",
                "How is the root-cause score calculated?",
                "How do I use the Fault Injection Lab?",
            ],
        )

    if any(k in q for k in ["local", "waiting", "interval", "overlap", "cascading"]):
        return ChatResponse(
            reply=(
                "NexRoot separates time spent inside a service from time spent waiting on downstream calls:\n\n"
                "Local Processing Time = Parent Span Duration - Union of Relevant Child Span Intervals.\n\n"
                "Overlapping concurrent child spans are merged using interval union so waiting time is never double-counted. "
                "If Database has 800 ms local processing and Payment has 850 ms waiting / 50 ms local, NexRoot identifies Database as the source of cascading latency rather than blaming Payment."
            ),
            suggestions=[
                "What is the current system status?",
                "How is the root-cause score calculated?",
                "What happens if a trace is incomplete?",
            ],
        )

    if any(k in q for k in ["score", "rank", "formula", "weight", "algorithm", "confidence"]):
        return ChatResponse(
            reply=(
                "NexRoot ranks the Top 3 suspected root causes using 5 weighted evidence signals multiplied by Trace Completeness:\n"
                "• W1 (0.30): Local Processing Anomaly (Z-score vs. historical baseline)\n"
                "• W2 (0.25): Temporal Precedence (earliest detected anomaly)\n"
                "• W3 (0.20): Dependency Evidence (NetworkX upstream caller impact)\n"
                "• W4 (0.15): Waiting-Time Propagation (callers waiting while their local time is normal)\n"
                "• W5 (0.10): Error Correlation\n\n"
                "Note: Scores are ranking points (not probability percentages) and are marked Inconclusive when evidence is insufficient."
            ),
            suggestions=[
                "What is the current system status?",
                "How do I use the Fault Injection Lab?",
                "What happens if a trace is incomplete?",
            ],
        )

    if any(k in q for k in ["fault", "inject", "lab", "test", "simulate", "replay"]):
        return ChatResponse(
            reply=(
                "You can test NexRoot in two ways:\n"
                "1. Fault Injection Lab: Choose a target service, fault type (High Latency, Database Bottleneck, CPU Spike, Error Injection, Dependency Failure, Memory Pressure), and intensity. NexRoot keeps the target strictly as hidden ground truth and checks whether the engine independently detects it.\n"
                "2. Interactive Incident Replay (on Root Cause Analysis): Run Scenario A (Database Bottleneck), Scenario B (Payment Bottleneck), or custom latencies."
            ),
            suggestions=[
                "What is the current system status?",
                "How does local vs waiting time work?",
                "Where do I view span waterfalls?",
            ],
        )

    if any(k in q for k in ["incomplete", "missing", "span", "trace"]):
        return ChatResponse(
            reply=(
                "NexRoot's trace validator checks for missing root spans, missing parent spans, cyclic span links, "
                "timestamp inconsistencies, and missing expected downstream spans. Incomplete traces lower the Trace Completeness score, "
                "display explicit warnings in Trace Explorer and Root Cause Analysis, and reduce ranking certainty without inventing missing telemetry."
            ),
            suggestions=[
                "What is the current system status?",
                "How is the root-cause score calculated?",
            ],
        )

    return ChatResponse(
        reply=(
            f"I'm the NexRoot AI Assistant. Right now NexRoot is tracking {svc_count} service(s), {trace_count} trace(s), and {open_inc} open incident(s).\n\n"
            "Ask me about:\n"
            "• Current system health or latest incident root cause\n"
            "• Local processing vs. downstream waiting time\n"
            "• Root-cause ranking weights & evidence signals\n"
            "• Fault Injection Lab, Incident Replay, or Incomplete Traces"
        ),
        suggestions=[
            "What is the current system status?",
            "How does local vs waiting time work?",
            "How is the root-cause score calculated?",
            "How do I use the Fault Injection Lab?",
        ],
    )
