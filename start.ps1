# Start both NexRoot FastAPI backend (port 8000) and Vite React frontend (port 5173)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\backend'; .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\frontend'; npm run dev"
Write-Host "NexRoot Backend: http://127.0.0.1:8000/docs"
Write-Host "NexRoot Frontend: http://localhost:5173"
