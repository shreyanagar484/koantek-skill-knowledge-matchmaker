# Run locally: FastAPI on :8000 (auto-reload) and Vite on :5173 (proxies /api to FastAPI).
# Open http://localhost:5173
$root = Split-Path -Parent $PSScriptRoot
$backend = Start-Process -PassThru -NoNewWindow -WorkingDirectory "$root\backend" `
    -FilePath "$root\.venv\Scripts\python.exe" -ArgumentList "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000"
try {
    Push-Location "$root\frontend"
    npm run dev
} finally {
    Pop-Location
    Stop-Process -Id $backend.Id -ErrorAction SilentlyContinue
}
