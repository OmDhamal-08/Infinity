$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $repoRoot 'backend\.venv\Scripts\python.exe'

if (-not (Test-Path $venvPython)) {
    throw "Virtual environment not found at $venvPython. Run .\scripts\setup.ps1 first."
}

& $venvPython -m infinity @args
exit $LASTEXITCODE
