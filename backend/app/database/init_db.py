from typing import Optional
from app.database.db import db_session

SCHEMA_SQL = """
-- 1. Services
CREATE TABLE IF NOT EXISTS services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    organization_id TEXT NOT NULL DEFAULT 'DEFAULT',
    name TEXT NOT NULL,
    display_name TEXT,
    environment TEXT NOT NULL DEFAULT 'production',
    health_status TEXT NOT NULL DEFAULT 'healthy',
    anomaly_status TEXT NOT NULL DEFAULT 'normal',
    avg_response_time_ms REAL NOT NULL DEFAULT 0.0,
    avg_local_processing_ms REAL NOT NULL DEFAULT 0.0,
    avg_waiting_time_ms REAL NOT NULL DEFAULT 0.0,
    error_rate REAL NOT NULL DEFAULT 0.0,
    cpu_usage REAL,
    memory_usage REAL,
    last_seen_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(organization_id, name)
);

-- 2. Traces
CREATE TABLE IF NOT EXISTS traces (
    trace_id TEXT PRIMARY KEY,
    root_service TEXT,
    root_operation TEXT,
    start_time_ns INTEGER NOT NULL,
    end_time_ns INTEGER NOT NULL,
    duration_ms REAL NOT NULL,
    span_count INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'ok',
    is_complete INTEGER NOT NULL DEFAULT 1,
    completeness_score REAL NOT NULL DEFAULT 1.0,
    missing_span_notes TEXT,
    telemetry_source TEXT NOT NULL DEFAULT 'real',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 3. Spans
CREATE TABLE IF NOT EXISTS spans (
    span_id TEXT PRIMARY KEY,
    trace_id TEXT NOT NULL,
    parent_span_id TEXT,
    service_name TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    start_time_ns INTEGER NOT NULL,
    end_time_ns INTEGER NOT NULL,
    duration_ms REAL NOT NULL,
    local_processing_ms REAL NOT NULL DEFAULT 0.0,
    waiting_time_ms REAL NOT NULL DEFAULT 0.0,
    inferred_waiting_ms REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'ok',
    error_message TEXT,
    attributes_json TEXT,
    telemetry_source TEXT NOT NULL DEFAULT 'real',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (trace_id) REFERENCES traces(trace_id) ON DELETE CASCADE
);

-- 4. Service Dependencies
CREATE TABLE IF NOT EXISTS service_dependencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    organization_id TEXT NOT NULL DEFAULT 'DEFAULT',
    source_service TEXT NOT NULL,
    target_service TEXT NOT NULL,
    call_count INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0,
    avg_latency_ms REAL NOT NULL DEFAULT 0.0,
    telemetry_source TEXT NOT NULL DEFAULT 'real',
    last_observed_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(organization_id, source_service, target_service, telemetry_source)
);

-- 5. Service Metrics (time-series)
CREATE TABLE IF NOT EXISTS service_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    organization_id TEXT NOT NULL DEFAULT 'DEFAULT',
    service_name TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    response_time_ms REAL NOT NULL,
    local_processing_ms REAL NOT NULL,
    waiting_time_ms REAL NOT NULL,
    error_rate REAL NOT NULL DEFAULT 0.0,
    request_count INTEGER NOT NULL DEFAULT 1,
    cpu_usage REAL,
    memory_usage REAL,
    telemetry_source TEXT NOT NULL DEFAULT 'real'
);

-- 6. Historical Baselines
CREATE TABLE IF NOT EXISTS historical_baselines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    organization_id TEXT NOT NULL DEFAULT 'DEFAULT',
    service_name TEXT NOT NULL,
    sample_count INTEGER NOT NULL DEFAULT 0,
    mean_local_ms REAL NOT NULL DEFAULT 0.0,
    std_local_ms REAL NOT NULL DEFAULT 0.0,
    median_local_ms REAL NOT NULL DEFAULT 0.0,
    p95_local_ms REAL NOT NULL DEFAULT 0.0,
    p99_local_ms REAL NOT NULL DEFAULT 0.0,
    mean_response_ms REAL NOT NULL DEFAULT 0.0,
    std_response_ms REAL NOT NULL DEFAULT 0.0,
    mean_waiting_ms REAL NOT NULL DEFAULT 0.0,
    std_waiting_ms REAL NOT NULL DEFAULT 0.0,
    mean_error_rate REAL NOT NULL DEFAULT 0.0,
    std_error_rate REAL NOT NULL DEFAULT 0.0,
    updated_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(organization_id, service_name)
);

-- 7. Incidents
CREATE TABLE IF NOT EXISTS incidents (
    incident_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'warning',
    status TEXT NOT NULL DEFAULT 'open',
    started_at TEXT NOT NULL,
    resolved_at TEXT,
    affected_services_json TEXT NOT NULL DEFAULT '[]',
    primary_root_cause TEXT,
    overall_latency_increase_pct REAL NOT NULL DEFAULT 0.0,
    error_count INTEGER NOT NULL DEFAULT 0,
    trace_completeness_score REAL NOT NULL DEFAULT 1.0,
    is_inconclusive INTEGER NOT NULL DEFAULT 0,
    investigation_summary TEXT,
    telemetry_source TEXT NOT NULL DEFAULT 'real',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- 8. Anomalies
CREATE TABLE IF NOT EXISTS anomalies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    organization_id TEXT NOT NULL DEFAULT 'DEFAULT',
    incident_id TEXT,
    service_name TEXT NOT NULL,
    anomaly_type TEXT NOT NULL,
    detected_at TEXT NOT NULL,
    observed_value REAL NOT NULL,
    baseline_value REAL NOT NULL,
    z_score REAL NOT NULL,
    severity TEXT NOT NULL DEFAULT 'warning',
    details_json TEXT,
    telemetry_source TEXT NOT NULL DEFAULT 'real',
    FOREIGN KEY (incident_id) REFERENCES incidents(incident_id) ON DELETE SET NULL
);

-- 9. Root Cause Analysis Results
CREATE TABLE IF NOT EXISTS root_cause_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    organization_id TEXT NOT NULL DEFAULT 'DEFAULT',
    incident_id TEXT NOT NULL,
    rank INTEGER NOT NULL,
    service_name TEXT NOT NULL,
    total_score REAL NOT NULL,
    local_anomaly_score REAL NOT NULL DEFAULT 0.0,
    temporal_precedence_score REAL NOT NULL DEFAULT 0.0,
    dependency_evidence_score REAL NOT NULL DEFAULT 0.0,
    waiting_propagation_score REAL NOT NULL DEFAULT 0.0,
    error_correlation_score REAL NOT NULL DEFAULT 0.0,
    trace_completeness_factor REAL NOT NULL DEFAULT 1.0,
    current_local_ms REAL NOT NULL DEFAULT 0.0,
    baseline_local_ms REAL NOT NULL DEFAULT 0.0,
    current_waiting_ms REAL NOT NULL DEFAULT 0.0,
    error_onset_at TEXT,
    evidence_json TEXT NOT NULL DEFAULT '[]',
    summary_text TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (incident_id) REFERENCES incidents(incident_id) ON DELETE CASCADE
);

-- 10. Fault Injection Scenarios (Ground truth isolated from root-cause engine)
CREATE TABLE IF NOT EXISTS fault_injection_scenarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id TEXT NOT NULL UNIQUE,
    scenario_name TEXT NOT NULL,
    target_service TEXT NOT NULL,
    fault_type TEXT NOT NULL,
    fault_intensity REAL NOT NULL,
    duration_seconds INTEGER NOT NULL DEFAULT 60,
    status TEXT NOT NULL DEFAULT 'active',
    started_at TEXT NOT NULL,
    stopped_at TEXT,
    detected_root_cause TEXT,
    detection_matched INTEGER
);

-- 11. Infrastructure Connections (Secure token_hash storage)
CREATE TABLE IF NOT EXISTS connections (
    connection_id TEXT PRIMARY KEY,
    connection_name TEXT NOT NULL,
    environment TEXT NOT NULL DEFAULT 'production',
    connection_method TEXT NOT NULL DEFAULT 'collector',
    language TEXT DEFAULT 'python',
    framework TEXT DEFAULT 'fastapi',
    target_service TEXT,
    token_hash TEXT NOT NULL,
    token_prefix TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting_for_telemetry',
    traces_received INTEGER NOT NULL DEFAULT 0,
    spans_received INTEGER NOT NULL DEFAULT 0,
    auth_failures INTEGER NOT NULL DEFAULT 0,
    last_telemetry_at TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    revoked_at TEXT
);

-- 12. Connection-scoped discovered services & dependencies
CREATE TABLE IF NOT EXISTS connection_services (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    connection_id TEXT NOT NULL,
    service_name TEXT NOT NULL,
    environment TEXT NOT NULL DEFAULT 'production',
    span_count INTEGER NOT NULL DEFAULT 0,
    last_seen TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(connection_id, service_name),
    FOREIGN KEY (connection_id) REFERENCES connections(connection_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS connection_dependencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    connection_id TEXT NOT NULL,
    source_service TEXT NOT NULL,
    destination_service TEXT NOT NULL,
    call_count INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0,
    average_latency REAL NOT NULL DEFAULT 0.0,
    UNIQUE(connection_id, source_service, destination_service),
    FOREIGN KEY (connection_id) REFERENCES connections(connection_id) ON DELETE CASCADE
);

-- Indexes for Trace IDs, Timestamps, Service Names, and Incident IDs
CREATE INDEX IF NOT EXISTS idx_traces_start_time ON traces(start_time_ns);
CREATE INDEX IF NOT EXISTS idx_traces_source ON traces(telemetry_source);

CREATE INDEX IF NOT EXISTS idx_spans_trace_id ON spans(trace_id);
CREATE INDEX IF NOT EXISTS idx_spans_service_name ON spans(service_name);
CREATE INDEX IF NOT EXISTS idx_spans_start_time ON spans(start_time_ns);

CREATE INDEX IF NOT EXISTS idx_metrics_service_time ON service_metrics(service_name, timestamp);
CREATE INDEX IF NOT EXISTS idx_metrics_timestamp ON service_metrics(timestamp);

CREATE INDEX IF NOT EXISTS idx_anomalies_incident_id ON anomalies(incident_id);
CREATE INDEX IF NOT EXISTS idx_anomalies_service_time ON anomalies(service_name, detected_at);

CREATE INDEX IF NOT EXISTS idx_incidents_started_at ON incidents(started_at);
CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);

CREATE INDEX IF NOT EXISTS idx_rc_incident_id ON root_cause_results(incident_id);
CREATE INDEX IF NOT EXISTS idx_rc_service_name ON root_cause_results(service_name);
CREATE INDEX IF NOT EXISTS idx_conn_status ON connections(status);
CREATE INDEX IF NOT EXISTS idx_conn_svc_conn_id ON connection_services(connection_id);
CREATE INDEX IF NOT EXISTS idx_conn_dep_conn_id ON connection_dependencies(connection_id);
"""


def init_db(db_path: Optional[str] = None) -> None:
    """Initialize all SQLite tables, indexes, and multi-tenant organization_id columns."""
    with db_session(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        # Ensure organization_id exists on all multi-tenant tables (safe migration for existing DBs)
        org_tables = [
            "services",
            "traces",
            "spans",
            "service_dependencies",
            "service_metrics",
            "historical_baselines",
            "incidents",
            "anomalies",
            "root_cause_results",
            "fault_injection_scenarios",
            "connections",
            "connection_services",
            "connection_dependencies",
        ]
        for tbl in org_tables:
            cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({tbl});").fetchall()}
            if "organization_id" not in cols:
                conn.execute(
                    f"ALTER TABLE {tbl} ADD COLUMN organization_id TEXT NOT NULL DEFAULT 'DEFAULT';"
                )
            conn.execute(
                f"CREATE INDEX IF NOT EXISTS idx_{tbl}_org_id ON {tbl}(organization_id);"
            )


def list_tables(db_path: Optional[str] = None) -> list[str]:
    """Return all user table names in the SQLite database."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;"
        ).fetchall()
        return [row["name"] for row in rows]
