from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.core.auth import OrgContext, get_org_context
from app.database.db import db_session
from app.root_cause.pipeline import get_incident_analysis, list_incidents

router = APIRouter(prefix="/help", tags=["Help AI ChatBot"])

# Base SRE, OpenTelemetry, & NexRoot research knowledge corpus
BASE_RESEARCH_CORPUS: List[Tuple[str, str]] = [
    (
        "What is NexRoot and how does it work?",
        "NexRoot is a dependency-aware root-cause analysis platform for distributed microservices. It ingests OpenTelemetry OTLP traces, separates local processing time from downstream waiting time using interval union, builds a directed NetworkX dependency graph, detects anomalies via Z-score and Isolation Forest, and ranks the top 3 probable root causes with evidence.",
    ),
    (
        "How does local processing time vs downstream waiting time work?",
        "Local Processing Time = Parent Span Duration - Union of Relevant Child Span Intervals. Overlapping concurrent child spans are merged using interval union so parallel calls are never double-counted. If a downstream database is slow (e.g. 800ms local), callers like Payment and Order show high waiting time while their own local time stays near baseline.",
    ),
    (
        "How is the root-cause ranking score calculated?",
        "NexRoot scores candidates using 5 normalized evidence signals multiplied by Trace Completeness: W1 (0.30) Local Processing Anomaly, W2 (0.25) Temporal Precedence, W3 (0.20) NetworkX Dependency Evidence, W4 (0.15) Waiting-Time Propagation, and W5 (0.10) Error Correlation. Scores are ranking points, not calibrated probabilities.",
    ),
    (
        "How do I connect OpenTelemetry or instrument my Python FastAPI service?",
        "Go to Integrations (OTLP), purchase a plan if in Live Mode, and create an integration to get a one-time nr_live_... Bearer token. Configure your OpenTelemetry Collector or Python FastAPI OTLPSpanExporter to send OTLP/HTTP JSON traces to /v1/traces with header 'Authorization: Bearer nr_live_...'.",
    ),
    (
        "What happens when distributed traces are incomplete or missing spans?",
        "NexRoot validates every trace for missing root spans, missing parent spans, cyclic links, timestamp skew, and missing expected downstream spans. Incomplete traces lower the Trace Completeness factor, display explicit warnings, and prevent unsupported high-confidence conclusions.",
    ),
    (
        "How does multi-tenant isolation and RBAC work in NexRoot?",
        "Every organization has an isolated workspace in Cloud Firestore and organization_id-scoped SQLite tables. Four RBAC roles exist: Admin (full control), Engineer (services, traces, incidents, integrations), Developer (assigned services only), and Viewer (read-only summaries). Permissions are enforced on every FastAPI endpoint.",
    ),
    (
        "How do I invite team members and assign roles?",
        "Admins can open Team & Members, enter an employee's email, choose a role and optional assigned services, and generate a 48-hour one-time invitation link. Share the link manually; when the employee signs in with that verified email, membership is activated atomically.",
    ),
    (
        "How does anomaly detection avoid false positives?",
        "NexRoot maintains rolling historical baselines (mean, standard deviation, median, P95, P99) in SQLite. It requires a minimum sample count before alerting, applies a relative variance floor for zero-std baselines, separates latency from error-rate anomalies, and uses Scikit-learn Isolation Forest for multivariate checks.",
    ),
    (
        "How do subscriptions and billing work in Live mode?",
        "Organizations can explore the website overview and features after signing in, and must purchase a Starter (₹2,999/mo), Professional (₹9,999/mo), or Enterprise (₹29,999+/mo) plan via the Checkout modal on the Subscription page before connecting live OpenTelemetry services.",
    ),
    (
        "What is the difference between Demo mode and Live mode?",
        "Demo mode uses local Firebase Emulators (demo-nexroot), includes pre-seeded organizations (ShopSphere, FinStack, CloudCart), and enables the Fault Injection Lab. Live mode connects to your real Firebase Spark project, requires email verification, disables synthetic fault injection, and requires a plan to connect live services.",
    ),
]


def _ensure_chat_tables() -> None:
    with db_session() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS chat_training_corpus (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                question TEXT NOT NULL,
                answer TEXT NOT NULL,
                helpful_votes INTEGER NOT NULL DEFAULT 1,
                source TEXT NOT NULL DEFAULT 'research',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            )
            """
        )
        cnt = conn.execute("SELECT COUNT(*) AS c FROM chat_training_corpus").fetchone()["c"]
        if cnt == 0:
            for q, a in BASE_RESEARCH_CORPUS:
                conn.execute(
                    "INSERT INTO chat_training_corpus (question, answer, source) VALUES (?, ?, 'research')",
                    (q, a),
                )
            # Also ingest local project documentation sections as research chunks
            root_dir = Path(__file__).resolve().parents[3]
            for doc_name in ["README.md", "ARCHITECTURE.md", "OPENTELEMETRY_SETUP.md", "FIREBASE_SETUP.md"]:
                doc_path = root_dir / doc_name
                if doc_path.exists():
                    text = doc_path.read_text(encoding="utf-8", errors="ignore").strip()
                    if text:
                        conn.execute(
                            "INSERT INTO chat_training_corpus (question, answer, source) VALUES (?, ?, ?)",
                            (f"{doc_name} documentation overview", text[:900], f"doc:{doc_name}"),
                        )


def _train_and_query(question: str) -> Tuple[str, float, int, int]:
    """Train TF-IDF model over research + learned user Q&A corpus and return best match."""
    _ensure_chat_tables()
    with db_session() as conn:
        rows = conn.execute(
            "SELECT id, question, answer, helpful_votes, source FROM chat_training_corpus"
        ).fetchall()

    docs = [f"{r['question']} {r['answer']}" for r in rows]
    learned_count = sum(1 for r in rows if r["source"] == "learned")

    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(docs)
    q_vec = vectorizer.transform([question])
    sims = cosine_similarity(q_vec, matrix).flatten()

    best_idx = int(np.argmax(sims))
    best_score = float(sims[best_idx])
    best_answer = str(rows[best_idx]["answer"])
    return best_answer, best_score, len(rows), learned_count


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)


class ChatFeedbackRequest(BaseModel):
    question: str = Field(..., min_length=1)
    answer: str = Field(..., min_length=1)


class ChatResponse(BaseModel):
    reply: str
    suggestions: List[str] = Field(default_factory=list)
    corpus_size: int = 0
    learned_questions: int = 0
    confidence: float = 0.0


@router.post("/chat", response_model=ChatResponse)
def help_chat(
    payload: ChatRequest,
    ctx: OrgContext = Depends(get_org_context),
) -> ChatResponse:
    """Self-training TF-IDF AI assistant grounded in research corpus + live organization telemetry."""
    q = payload.message.strip()
    q_lower = q.lower()
    org_id = ctx.organization_id

    # Gather live workspace snapshot for this organization
    with db_session() as conn:
        svc_rows = conn.execute(
            "SELECT name, health_status, avg_response_time_ms FROM services WHERE organization_id = ?",
            (org_id,),
        ).fetchall()
        trace_count = conn.execute(
            "SELECT COUNT(*) AS c FROM traces WHERE organization_id = ?",
            (org_id,),
        ).fetchone()["c"]
        open_inc = conn.execute(
            "SELECT COUNT(*) AS c FROM incidents WHERE organization_id = ? AND status = 'open'",
            (org_id,),
        ).fetchone()["c"]

    incidents = list_incidents(organization_id=org_id)
    latest_inc = incidents[0] if incidents else None

    # Train TF-IDF on current corpus and find best semantic match
    matched_answer, sim_score, corpus_size, learned_count = _train_and_query(q)

    # Check if question asks about live status / incidents / services
    wants_live = any(
        w in q_lower
        for w in ["status", "health", "my ", "current", "incident", "service", "slow", "error", "wrong", "root cause"]
    )

    parts: List[str] = []
    if wants_live:
        svc_names = [r["name"] for r in svc_rows]
        crit = [r["name"] for r in svc_rows if r["health_status"] == "critical"]
        live_block = (
            f"Workspace '{ctx.organization_name}' ({org_id}) Live Status:\n"
            f"• Services: {len(svc_rows)} ({', '.join(svc_names[:6]) if svc_names else 'None connected yet'})\n"
            f"• Traces: {trace_count} | Open Incidents: {open_inc}"
        )
        if crit:
            live_block += f" | Critical: {', '.join(crit)}"
        if latest_inc:
            analysis = get_incident_analysis(latest_inc.incident_id, organization_id=org_id)
            top = analysis.candidates[0] if analysis and analysis.candidates else None
            live_block += f"\n• Latest Incident: {latest_inc.incident_id} — Suspected Root Cause: {latest_inc.primary_root_cause or 'Inconclusive'}"
            if top:
                live_block += f" ({top.total_score:.1f} pts, Local: {top.current_local_ms:.1f}ms vs Baseline: {top.baseline_local_ms:.1f}ms)"
        parts.append(live_block)

    if sim_score >= 0.08:
        parts.append(matched_answer)
    elif not parts:
        parts.append(
            f"Here is what I found for '{q}' in NexRoot:\n\n{matched_answer}\n\n"
            f"(Currently tracking {len(svc_rows)} services and {trace_count} traces in {ctx.organization_name}. "
            "You can ask about any service, incident, OpenTelemetry setup, RBAC role, or root-cause metric.)"
        )

    reply = "\n\n".join(parts)

    # Automatically learn from every new user question to continuously improve the TF-IDF model
    with db_session() as conn:
        exists = conn.execute(
            "SELECT id FROM chat_training_corpus WHERE lower(question) = lower(?)",
            (q,),
        ).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO chat_training_corpus (question, answer, source) VALUES (?, ?, 'learned')",
                (q, reply),
            )
            learned_count += 1
            corpus_size += 1

    return ChatResponse(
        reply=reply,
        suggestions=[
            "What is my current workspace health and latest incident?",
            "How does local processing vs waiting time work?",
            "How do I connect OpenTelemetry in Production?",
        ],
        corpus_size=corpus_size,
        learned_questions=learned_count,
        confidence=round(sim_score, 3),
    )


@router.post("/feedback")
def help_feedback(
    payload: ChatFeedbackRequest,
    ctx: OrgContext = Depends(get_org_context),
) -> dict:
    """Reinforce a helpful Q&A pair in the self-training corpus."""
    _ensure_chat_tables()
    with db_session() as conn:
        row = conn.execute(
            "SELECT id FROM chat_training_corpus WHERE lower(question) = lower(?)",
            (payload.question.strip(),),
        ).fetchone()
        if row:
            conn.execute(
                "UPDATE chat_training_corpus SET helpful_votes = helpful_votes + 1 WHERE id = ?",
                (row["id"],),
            )
        else:
            conn.execute(
                "INSERT INTO chat_training_corpus (question, answer, helpful_votes, source) VALUES (?, ?, 2, 'learned')",
                (payload.question.strip(), payload.answer.strip()),
            )
    return {"status": "trained"}
