$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot 'backend'
$venvPython = Join-Path $backendDir '.venv\Scripts\python.exe'

if (-not (Test-Path $venvPython)) {
    throw "Virtual environment not found at $venvPython. Run .\scripts\setup.ps1 first."
}

Push-Location $backendDir
try {
    Write-Host "Running ruff check..."
    & $venvPython -m ruff check .
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "Running ruff format --check..."
    & $venvPython -m ruff format --check .
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "Running pyright..."
    & $venvPython -m pyright
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "Running pytest..."
    & $venvPython -m pytest -m "not hardware" --cov=infinity --cov-report=term-missing
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}

Write-Host "All quality checks passed."
