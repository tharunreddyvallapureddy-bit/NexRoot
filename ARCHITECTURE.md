# NexRoot Architecture

**NexRoot** (*Trace the Failure. Find the Root. Restore Faster.*) is a multi-tenant B2B SaaS observability and root-cause analysis platform built on a ₹0 zero-cost stack:

- **Authentication & Business Metadata**: Firebase Authentication (Email/Password) + Cloud Firestore (via FastAPI Admin SDK only; `firestore.rules` denies direct browser access).
- **High-Frequency Telemetry Storage**: Local SQLite (`WAL` mode) scoped by `organization_id` across `traces`, `spans`, `service_dependencies`, `service_metrics`, `historical_baselines`, `incidents`, `anomalies`, `root_cause_results`, and `connections`.
- **OTLP/HTTP Ingestion**: `POST /v1/traces` and `POST /api/otlp/v1/traces` authenticated with SHA-256-hashed `nr_live_...` Bearer tokens that resolve `organization_id` server-side.
- **Core Analysis Engine**:
  1. Interval-union local processing vs. downstream waiting time (`timing.py`).
  2. NetworkX directed dependency graph (`dependency_graph.py`).
  3. Z-score & Isolation Forest anomaly detection (`detector.py`).
  4. 5-signal weighted root-cause ranker + evidence-based summary (`ranker.py`, `summary.py`).
