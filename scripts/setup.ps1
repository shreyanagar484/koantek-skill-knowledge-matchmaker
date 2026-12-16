# One-time local setup: Python virtual env + backend deps, npm deps.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".venv")) {
    $py = (Get-Command py -ErrorAction SilentlyContinue)
    if ($py) { py -3.12 -m venv .venv } else { python -m venv .venv }
}
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt

Push-Location frontend
npm install
Pop-Location

if (-not (Test-Path "backend\.env")) {
    Copy-Item backend\.env.example backend\.env
    Write-Host "Created backend\.env - set DEV_USER_EMAIL to your workspace email." -ForegroundColor Yellow
}
Write-Host "Setup complete." -ForegroundColor Green
