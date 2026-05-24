Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$frontendRoot = Join-Path $projectRoot "frontend"

Set-Location $frontendRoot
npm.cmd run dev -- --host 127.0.0.1 --port 5173
