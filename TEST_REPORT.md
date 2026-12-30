# NexRoot Test Report

## Backend Automated Test Suite (`pytest app\tests -v`)
- `test_anomaly.py`: Historical baseline statistics, Z-score detection, minimum sample guard.
- `test_connect_infrastructure.py`: Empty initial topology, `nr_live_` token issuance, 401 unauthenticated/revoked rejection, OTLP ingestion, span deduplication, blind connection verification, NetworkX edge discovery.
- `test_e2e_scenarios.py`: Incomplete trace warning propagation and multi-anomaly ranking.
- `test_health_and_db.py`: SQLite schema initialization and `/api/health`.
- `test_rbac_and_isolation.py`: 401 unauthorized rejection, Viewer/Engineer/Developer RBAC enforcement, and cross-organization tenant isolation (`ORG-1001` vs `ORG-1002`).
- `test_root_cause.py`: Database bottleneck & Payment bottleneck ranking + investigation summary generation.
- `test_simulation.py`: Blind Fault Injection Lab (`start`, `stop`, `reset`) and Interactive Incident Replay.
- `test_timing.py`: Interval-union merging for overlapping concurrent child spans and async spans.
- `test_topology.py`: NetworkX graph queries and monitoring endpoints.
- `test_traces.py`: Span validation, incomplete trace detection, and synthetic telemetry isolation.

## Frontend Build (`npm run build`)
- `tsc -b && vite build` verified with zero TypeScript errors.
