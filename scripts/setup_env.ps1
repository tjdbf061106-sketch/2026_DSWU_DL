# Recreate the verified CPU-only screening environment on a Windows machine.
# Usage:  powershell -ExecutionPolicy Bypass -File scripts\setup_env.ps1
# This installs packages and checks inputs only. It runs no predictions.

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $repoRoot

if (-not (Test-Path ".venv")) {
    Write-Host "Creating .venv ..."
    python -m venv .venv
} else {
    Write-Host ".venv already exists; reusing it."
}

$python = Join-Path $repoRoot ".venv\Scripts\python.exe"

Write-Host "Installing pinned screening dependencies ..."
& $python -m pip install --upgrade pip
& $python -m pip install -r requirements.screening.lock.txt

Write-Host ""
Write-Host "Checking environment and local inputs ..."
& $python scripts\check_environment.py

Write-Host ""
Write-Host "Done. Local inputs belong in data\ and are not tracked by Git."
Write-Host "See docs\environment_setup.md for what is still missing (ADMET-AI, GNINA/Docker)."
