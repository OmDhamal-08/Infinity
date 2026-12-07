$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$desktopDir = Join-Path $repoRoot 'desktop'
$venvPython = Join-Path $repoRoot 'backend\.venv\Scripts\python.exe'

if (-not (Test-Path $venvPython)) {
    throw "Backend virtual environment not found at $venvPython. Run .\scripts\setup.ps1 first."
}

$env:INFINITY_DEV_PYTHON = $venvPython

# Ensure Rust cargo bin under D:\DevTools is discoverable when installed there.
$devToolsCargo = 'D:\DevTools\Rust\cargo\bin'
if ((Test-Path $devToolsCargo) -and ($env:PATH -notlike "*$devToolsCargo*")) {
    $env:PATH = "$devToolsCargo;$env:PATH"
}

Push-Location $desktopDir
try {
    Write-Host "Starting Infinity Desktop (Tauri 2 + React + FastAPI sidecar)..."
    npm run tauri dev
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
