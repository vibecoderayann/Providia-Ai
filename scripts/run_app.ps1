$ErrorActionPreference = "Stop"

Set-Location (Split-Path -Parent $PSScriptRoot)

$VenvPython = ".\.venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "[!] Virtual environment not detected." -ForegroundColor Red
    Write-Host "    Please initialize your environment first: .\scripts\setup.ps1" -ForegroundColor Yellow
    exit 1
}

Write-Host "[*] Starting Providia Web Application on http://127.0.0.1:5000 ..." -ForegroundColor Cyan
& $VenvPython app.py
