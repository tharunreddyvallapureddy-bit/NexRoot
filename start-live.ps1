# NexRoot Live Firebase Spark Startup (Project: nexroot-f062f)
if (-not (Test-Path "$PSScriptRoot\backend\firebase-service-account.json")) {
    Write-Error "Missing backend\firebase-service-account.json! Download it from Firebase Console -> nexroot-f062f -> Project Settings -> Service Accounts -> Generate new private key."
    exit 1
}

Write-Host "=== Starting NexRoot in LIVE Firebase Spark Mode (nexroot-f062f) ===" -ForegroundColor Cyan

Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\backend'; `$env:NEXROOT_MODE='live'; `$env:NEXROOT_FIREBASE_PROJECT_ID='nexroot-f062f'; `$env:NEXROOT_FIREBASE_CREDENTIALS_PATH='firebase-service-account.json'; .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\frontend'; `$env:VITE_NEXROOT_MODE='live'; npm run dev"

Write-Host "NexRoot Live Frontend: http://localhost:5173" -ForegroundColor Green
Write-Host "NexRoot Live Backend : http://127.0.0.1:8001" -ForegroundColor Green
