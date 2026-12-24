# LinguaBridge AI — Windows 10/11 Development Setup Script
$ErrorActionPreference = "Stop"

Write-Host "=== LinguaBridge AI Windows Setup ===" -ForegroundColor Green

# 1. Create .env if missing
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example — remember to add GEMINI_API_KEY!" -ForegroundColor Yellow
}

# 2. Create Python virtual environment
if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

$venvPy = ".\.venv\Scripts\python.exe"
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -e ".\audio-engine"
& $venvPy -m pip install -r ".\backend\requirements.txt"

# Try installing Windows WASAPI audio libs
Write-Host "Installing Windows WASAPI audio libraries (PyAudioWPatch / sounddevice)..." -ForegroundColor Cyan
try {
    & $venvPy -m pip install PyAudioWPatch sounddevice
} catch {
    Write-Warning "Could not install PyAudioWPatch/sounddevice for this Python version. Python 3.12/3.13 is recommended for pre-built Windows wheels."
}

# 3. Install frontend & desktop packages
Push-Location frontend
npm install
Pop-Location

Push-Location desktop
npm install
Pop-Location

Write-Host ""
Write-Host "Setup complete! Run .\scripts\dev.ps1 to start LinguaBridge AI." -ForegroundColor Green
