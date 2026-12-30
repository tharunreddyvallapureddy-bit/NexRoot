# OpenTelemetry Setup Guide

1. Sign in to NexRoot and open **Integrations (OTLP)** (`/integrations`).
2. Create an integration to receive a one-time `nr_live_...` Bearer token.
3. Configure your application or OpenTelemetry Collector to export OTLP/HTTP JSON traces to:
   - `http://127.0.0.1:8000/v1/traces` (or `http://host.docker.internal:8000/v1/traces` from Docker)
   - Header: `Authorization: Bearer nr_live_<your_token>`
4. Or test immediately using the included sample generator:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe scripts\generate_telemetry.py --token nr_live_<your_token>
   ```
