param(
    [switch]$BackendOnly,
    [switch]$SkipRust
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot 'backend'
$desktopDir = Join-Path $repoRoot 'desktop'
$tauriDir = Join-Path $desktopDir 'src-tauri'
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

if (-not $BackendOnly -and (Test-Path (Join-Path $desktopDir 'package.json'))) {
    Push-Location $desktopDir
    try {
        Write-Host "Running frontend typecheck..."
        npm run typecheck
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

        Write-Host "Running frontend tests..."
        npm test
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

        Write-Host "Running frontend build..."
        npm run build
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }
    finally {
        Pop-Location
    }

    if (-not $SkipRust -and (Test-Path (Join-Path $tauriDir 'Cargo.toml'))) {
        Push-Location $tauriDir
        try {
            Write-Host "Running Rust cargo test..."
            cargo test
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

            Write-Host "Running Rust cargo clippy..."
            cargo clippy --all-targets -- -D warnings
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        }
        finally {
            Pop-Location
        }
    }
}

Write-Host "All quality checks passed."
