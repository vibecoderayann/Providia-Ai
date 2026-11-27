$ErrorActionPreference = "Stop"

Set-Location (Split-Path -Parent $PSScriptRoot)

Write-Host "[*] Configuring Providia Environment..." -ForegroundColor Cyan

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "[!] Python was not found in PATH." -ForegroundColor Red
    Write-Host "    Install Python 3.12 and make sure 'Add python.exe to PATH' is checked." -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path ".\.venv")) {
    Write-Host "[*] Creating Python virtual environment in .venv ..." -ForegroundColor Gray
    python -m venv .venv
}

$VenvPython = ".\.venv\Scripts\python.exe"
$VenvPip = ".\.venv\Scripts\pip.exe"

Write-Host "[*] Upgrading pip tooling..." -ForegroundColor Gray
& $VenvPython -m pip install --upgrade pip

if (Test-Path "requirements-core.txt") {
    Write-Host "[*] Installing core dependencies..." -ForegroundColor Gray
    & $VenvPip install -r requirements-core.txt
}

if (Test-Path "requirements-torch-cu128.txt") {
    Write-Host "[*] Installing PyTorch acceleration dependencies..." -ForegroundColor Gray
    & $VenvPip install -r requirements-torch-cu128.txt
}

if (Test-Path "requirements-ai.txt") {
    Write-Host "[*] Installing AI & model dependencies..." -ForegroundColor Gray
    & $VenvPip install -r requirements-ai.txt
}

Write-Host "`n[+] Providia environment setup completed successfully!" -ForegroundColor Green
Write-Host "    To launch the web interface, execute: .\scripts\run_app.ps1" -ForegroundColor Cyan
