$ErrorActionPreference = "Stop"

Set-Location (Split-Path -Parent $PSScriptRoot)

$VenvPython = ".\.venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "[!] Virtual environment not detected." -ForegroundColor Red
    Write-Host "    Please initialize your environment first: .\scripts\setup.ps1" -ForegroundColor Yellow
    exit 1
}

Write-Host "[*] Executing Providia Benchmark Suite..." -ForegroundColor Cyan
& $VenvPython run_eval.py --input-dir "data\input" --skip-model @args
