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

function Find-Python {
    $candidates = @()
    if ($env:SPEAKY_PYTHON) { $candidates += ,@($env:SPEAKY_PYTHON) }
    $candidates += ,@("py", "-3")
    $candidates += ,@("python")

    foreach ($cand in $candidates) {
        $exe = Get-Command $cand[0] -ErrorAction SilentlyContinue
        if (-not $exe) { continue }
        $args = @()
        if ($cand.Length -gt 1) { $args += $cand[1..($cand.Length - 1)] }
        try {
            & $exe.Source @args -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                return ,@($exe.Source) + $args
            }
        } catch {
            continue
        }
    }
    return $null
}

$pythonCmd = Find-Python
if (-not $pythonCmd) {
    Write-Error "Python 3.10+ not found. Install Python 3.10+ (python.org or winget) or set SPEAKY_PYTHON and re-run."
    exit 1
}

if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment at $venvDir..."
    $exe = $pythonCmd[0]
    $prefix = if ($pythonCmd.Length -gt 1) { $pythonCmd[1..($pythonCmd.Length - 1)] } else { @() }
    & $exe @prefix -m venv $venvDir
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
