param(
    [switch]$Gpu,
    [switch]$SkipModels
)

$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot 'backend'
$venvDir = Join-Path $backendDir '.venv'
$venvPython = Join-Path $venvDir 'Scripts\python.exe'

function Resolve-Python311 {
    if ($env:INFINITY_PYTHON) {
        if (-not (Test-Path $env:INFINITY_PYTHON)) {
            throw "INFINITY_PYTHON points to a missing path: $env:INFINITY_PYTHON"
        }
        return @{ Exe = $env:INFINITY_PYTHON; Args = @() }
    }

    $pyCmd = Get-Command py -ErrorAction SilentlyContinue
    if ($pyCmd) {
        $null = & py -3.11 -c "import sys; sys.exit(0)" 2>$null
        if ($LASTEXITCODE -eq 0) {
            return @{ Exe = 'py'; Args = @('-3.11') }
        }
    }

    $localPy311 = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'
    if (Test-Path $localPy311) {
        return @{ Exe = $localPy311; Args = @() }
    }

    throw "Python 3.11 was not found. Install Python 3.11 or set INFINITY_PYTHON to the python.exe path."
}

$python = Resolve-Python311
Write-Host "Using Python 3.11: $($python.Exe) $($python.Args -join ' ')"

if (-not (Test-Path $venvPython)) {
    Write-Host "Creating virtual environment at $venvDir..."
    & $python.Exe @($python.Args) -m venv $venvDir
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create virtual environment."
    }
}

Write-Host "Upgrading pip..."
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    throw "Failed to upgrade pip."
}

$extras = if ($Gpu) { "dev,gpu" } else { "dev" }
Write-Host "Installing backend package with [$extras] dependencies..."
& $venvPython -m pip install -e "$backendDir[$extras]"
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install backend dependencies."
}

if (-not $SkipModels) {
    Write-Host "Downloading local voice models..."
    & $venvPython -m infinity models download
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to download local voice models."
    }
}

Write-Host ""
Write-Host "Setup complete. Next steps:"
Write-Host "  .\scripts\run_dev.ps1 info"
Write-Host "  .\scripts\run_dev.ps1 text"
Write-Host "  .\scripts\run_dev.ps1 voice"
Write-Host "  .\scripts\check.ps1"
