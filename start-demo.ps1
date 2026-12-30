# NexRoot One-Command Local Demo Startup (Firebase Emulators + FastAPI + Vite)
$ErrorActionPreference = "Stop"

Write-Host "=== Starting NexRoot Local Demo (demo-nexroot) ===" -ForegroundColor Cyan

# 1. Port availability check
$ports = @(5173, 8000, 9099, 8080, 4000)
foreach ($p in $ports) {
    $inUse = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
    if ($inUse) {
        Write-Warning "Port $p is already in use (PID: $($inUse.OwningProcess)). Ensure it is not conflicting."
    }
}

# 2. Ensure demo .env configuration
$env:NEXROOT_MODE = "demo"
$env:NEXROOT_FIREBASE_PROJECT_ID = "demo-nexroot"
$env:NEXROOT_FIREBASE_AUTH_EMULATOR_HOST = "127.0.0.1:9099"
$env:NEXROOT_FIRESTORE_EMULATOR_HOST = "127.0.0.1:8080"

# 3. Start Firebase Emulators (Auth: 9099, Firestore: 8080, UI: 4000)
if (Get-Command firebase -ErrorAction SilentlyContinue) {
    Write-Host "Starting Firebase Emulators..."
    Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; firebase emulators:start --project demo-nexroot"
    Write-Host "Waiting for Firebase Auth Emulator (9099) & Firestore Emulator (8080)..."
    $ready = $false
    for ($i = 0; $i -lt 30; $i++) {
        $authOk = Test-NetConnection -ComputerName 127.0.0.1 -Port 9099 -InformationLevel Quiet -WarningAction SilentlyContinue
        $fsOk = Test-NetConnection -ComputerName 127.0.0.1 -Port 8080 -InformationLevel Quiet -WarningAction SilentlyContinue
        if ($authOk -and $fsOk) { $ready = $true; break }
        Start-Sleep -Seconds 2
    }
    if ($ready) {
        Write-Host "Seeding demo organizations & verified emulator accounts..."
        & "$PSScriptRoot\backend\.venv\Scripts\python.exe" "$PSScriptRoot\backend\scripts\seed_demo.py"
    } else {
        Write-Warning "Emulators did not respond in time; check the Firebase Emulator window."
    }
} else {
    Write-Warning "firebase-tools not installed. Run .\setup.ps1 or 'npm install -g firebase-tools'."
}

# 4. Start FastAPI Backend (port 8000, includes /v1/traces OTLP/HTTP receiver)
Write-Host "Starting FastAPI backend on http://127.0.0.1:8000..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\backend'; `$env:NEXROOT_MODE='demo'; `$env:NEXROOT_FIREBASE_PROJECT_ID='demo-nexroot'; `$env:NEXROOT_FIREBASE_AUTH_EMULATOR_HOST='127.0.0.1:9099'; `$env:NEXROOT_FIRESTORE_EMULATOR_HOST='127.0.0.1:8080'; .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000"

# 5. Start Vite React Frontend (port 5173)
Write-Host "Starting Vite frontend on http://localhost:5173..."
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot\frontend'; `$env:VITE_NEXROOT_MODE='demo'; npm run dev"

Write-Host ""
Write-Host "NexRoot Application : http://localhost:5173" -ForegroundColor Green
Write-Host "FastAPI Docs        : http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host "OTLP HTTP Endpoint  : http://127.0.0.1:8000/v1/traces" -ForegroundColor Green
Write-Host "Firebase Emulator UI: http://127.0.0.1:4000" -ForegroundColor Green
Write-Host "Demo Credentials    : See DEMO_CREDENTIALS.md (or click 'Explore Demo Workspace' on /login)" -ForegroundColor Yellow

Start-Process "http://localhost:5173"
