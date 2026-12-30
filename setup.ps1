# NexRoot Prerequisites & Dependency Setup (Zero-Cost Local Stack)
Write-Host "=== NexRoot Setup ===" -ForegroundColor Cyan

# Check Python, Node, Java
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Error "Python 3.11+ is required."; exit 1 }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { Write-Error "Node.js 20+ is required."; exit 1 }
if (-not (Get-Command java -ErrorAction SilentlyContinue)) { Write-Warning "Java 11+ is required to run Firebase Emulators." }

# Backend venv & packages
if (-not (Test-Path "$PSScriptRoot\backend\.venv")) {
    Write-Host "Creating Python virtual environment..."
    python -m venv "$PSScriptRoot\backend\.venv"
}
& "$PSScriptRoot\backend\.venv\Scripts\pip.exe" install -r "$PSScriptRoot\backend\requirements.txt"

# Frontend packages
Push-Location "$PSScriptRoot\frontend"
npm install
Pop-Location

# Firebase CLI check
if (-not (Get-Command firebase -ErrorAction SilentlyContinue)) {
    Write-Host "Installing firebase-tools globally via npm (free)..." -ForegroundColor Yellow
    npm install -g firebase-tools
}

if (-not (Test-Path "$PSScriptRoot\backend\.env")) { Copy-Item "$PSScriptRoot\backend\.env.example" "$PSScriptRoot\backend\.env" }
if (-not (Test-Path "$PSScriptRoot\frontend\.env")) { Copy-Item "$PSScriptRoot\frontend\.env.example" "$PSScriptRoot\frontend\.env" }

Write-Host "Setup complete! Run .\start-demo.ps1 to launch the local demo." -ForegroundColor Green
