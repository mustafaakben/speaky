<#
.SYNOPSIS
Portable installer for the Speaky desktop app on Windows.

.DESCRIPTION
Creates a local .venv inside the repo, installs app\requirements.txt,
prepares .env if missing, and creates the Speaky Start menu shortcut.

.EXAMPLE
powershell -ExecutionPolicy Bypass -File app\install.ps1
#>
$ErrorActionPreference = "Stop"

$appDir = $PSScriptRoot
$rootDir = Split-Path -Parent $appDir
$venvDir = Join-Path $rootDir ".venv"
$venvPython = Join-Path $venvDir "Scripts\python.exe"

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    $pythonCmd = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $pythonCmd) {
    Write-Error "Python 3.10+ not found on PATH. Install Python first."
    exit 1
}

if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment at $venvDir..."
    if ($pythonCmd.Name -eq "py.exe") {
        & $pythonCmd.Source -3 -m venv $venvDir
    } else {
        & $pythonCmd.Source -m venv $venvDir
    }
}

Write-Host "Installing Speaky app dependencies..."
& $venvPython -m pip install --upgrade pip | Out-Null
& $venvPython -m pip install -r (Join-Path $appDir "requirements.txt")

$envFile = Join-Path $rootDir ".env"
$envExample = Join-Path $rootDir ".env.example"
if (-not (Test-Path $envFile) -and (Test-Path $envExample)) {
    Copy-Item $envExample $envFile
    Write-Host ""
    Write-Host "Created $envFile from .env.example."
    Write-Host "Add your GEMINI_API_KEY there before launching Speaky."
}

& (Join-Path $appDir "windows-shortcut.ps1")

Write-Host ""
Write-Host "Speaky is ready! Launch 'Speaky' from your Start menu, or run:"
Write-Host "  `"$venvPython`" `"$appDir\orb.py`""
