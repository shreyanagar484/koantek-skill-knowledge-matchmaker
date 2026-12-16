# Run all automated tests. Backend integration tests use a throw-away schema on Lakebase
# (configured in backend\.env) and are skipped automatically if no database is configured.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Push-Location "$root\backend"
& "$root\.venv\Scripts\python.exe" -m pytest
$backendExit = $LASTEXITCODE
Pop-Location

Push-Location "$root\frontend"
npm run typecheck
$tscExit = $LASTEXITCODE
npm test
$feExit = $LASTEXITCODE
Pop-Location

if ($backendExit -ne 0 -or $tscExit -ne 0 -or $feExit -ne 0) { exit 1 }
Write-Host "All tests passed." -ForegroundColor Green
