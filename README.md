# NexRoot — Cross-Service Root-Cause Graph Engine
**Team TransformX | Abhinava 2K26 | Problem ID: ABH26-CLD-G03**
> *Trace the Failure. Find the Root. Restore Faster.*

## Quick Start (Localhost — ₹0 Zero-Cost Stack)

### 1. First-Time Setup
```powershell
.\setup.ps1
```

### 2. Start Local Demo (Firebase Emulators + FastAPI + Vite)
```powershell
.\start-demo.ps1
```
- **NexRoot Application**: http://localhost:5173
- **FastAPI Docs**: http://127.0.0.1:8000/docs
- **OTLP/HTTP Receiver**: http://127.0.0.1:8000/v1/traces
- **Firebase Emulator UI**: http://127.0.0.1:4000
- **Demo Accounts**: See [DEMO_CREDENTIALS.md](DEMO_CREDENTIALS.md) or click **Explore Demo Workspace** on `/login`.

### 3. Stop Demo
```powershell
.\stop-demo.ps1
```

### 4. Run Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest app\tests -v
```

## Documentation
- [FIREBASE_SETUP.md](FIREBASE_SETUP.md)
- [DEMO_CREDENTIALS.md](DEMO_CREDENTIALS.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [OPENTELEMETRY_SETUP.md](OPENTELEMETRY_SETUP.md)
- [TEST_REPORT.md](TEST_REPORT.md)
