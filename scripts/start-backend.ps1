Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$backendRoot = Join-Path $projectRoot "backend"

Set-Location $backendRoot
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
