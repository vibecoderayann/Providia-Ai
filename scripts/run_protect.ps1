$ErrorActionPreference = "Stop"

Set-Location (Split-Path -Parent $PSScriptRoot)

if ($args.Count -lt 1) {
    Write-Host "Usage: .\scripts\run_protect.ps1 <path_to_image>" -ForegroundColor Yellow
    Write-Host "Example: .\scripts\run_protect.ps1 data\input\sample.png" -ForegroundColor Gray
    exit 1
}

$VenvPython = ".\.venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "[!] Virtual environment not detected." -ForegroundColor Red
    Write-Host "    Please initialize your environment first: .\scripts\setup.ps1" -ForegroundColor Yellow
    exit 1
}

Write-Host "[*] Immunizing image with Providia: $($args[0])" -ForegroundColor Cyan
& $VenvPython run_protect.py $args[0]
