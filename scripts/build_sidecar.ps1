$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $repoRoot 'backend'
$venvPyInstaller = Join-Path $backendDir '.venv\Scripts\pyinstaller.exe'
$specFile = Join-Path $backendDir 'infinity_sidecar.spec'
$distDir = Join-Path $backendDir 'dist\infinity-backend'
$targetDir = Join-Path $repoRoot 'desktop\src-tauri\resources\backend'

if (-not (Test-Path $venvPyInstaller)) {
    throw "PyInstaller not found at $venvPyInstaller. Install with: .\backend\.venv\Scripts\python.exe -m pip install -e 'backend[packaging]'"
}

Push-Location $backendDir
try {
    Write-Host "Building Infinity Python --onedir sidecar..."
    & $venvPyInstaller --noconfirm --clean $specFile
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}

if (-not (Test-Path (Join-Path $distDir 'infinity-backend.exe'))) {
    throw "Expected sidecar executable missing at $distDir\infinity-backend.exe"
}

Write-Host "Syncing sidecar bundle into $targetDir..."
New-Item -ItemType Directory -Force -Path $targetDir | Out-Null
Get-ChildItem -Path $targetDir -Force | Where-Object { $_.Name -ne 'README.txt' } | Remove-Item -Recurse -Force
Copy-Item -Path (Join-Path $distDir '*') -Destination $targetDir -Recurse -Force

Write-Host "Sidecar build complete: $targetDir\infinity-backend.exe"
