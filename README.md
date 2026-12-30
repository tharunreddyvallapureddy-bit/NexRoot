# NexRoot — Cross-Service Root-Cause Graph Engine

NexRoot is an AI-assisted observability and dependency-aware root-cause analysis platform for distributed microservices.

## Architecture
- **Backend (`backend/`)**: FastAPI, SQLite, NetworkX, NumPy, Pandas, Scikit-learn (Isolation Forest), Pydantic.
- **Frontend (`frontend/`)**: React, TypeScript, Vite, Tailwind CSS, React Flow (`@xyflow/react`), Recharts, Lucide React, Axios.

## Running the Backend
```powershell
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

## Running the Frontend
```powershell
cd frontend
npm run dev
```

## Running Backend Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest app\tests -v
```
