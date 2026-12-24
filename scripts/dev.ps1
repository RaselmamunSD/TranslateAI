# LinguaBridge AI — Launch Backend + Frontend Dev Stack
$ErrorActionPreference = "Stop"

$venvPy = ".\.venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    $venvPy = "python"
}

Write-Host "Starting LinguaBridge AI FastAPI backend on http://127.0.0.1:8765 ..." -ForegroundColor Green
$backend = Start-Process -FilePath $venvPy `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8765", "--reload" `
    -WorkingDirectory "backend" -PassThru

Write-Host "Starting Vite React frontend on http://127.0.0.1:5173 ..." -ForegroundColor Green
$frontend = Start-Process -FilePath "npm" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory "frontend" -PassThru

Write-Host "Press Ctrl+C to stop both services." -ForegroundColor Yellow
try {
    Wait-Process -Id $backend.Id, $frontend.Id
} finally {
    Stop-Process -Id $backend.Id -ErrorAction SilentlyContinue
    Stop-Process -Id $frontend.Id -ErrorAction SilentlyContinue
}
