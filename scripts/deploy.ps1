# Build the UI, deploy the bundle (Lakebase instance + app) and start the app.
#   .\scripts\deploy.ps1                 # default CLI profile, target dev
#   .\scripts\deploy.ps1 -CliProfile myws
param(
    [string]$CliProfile = $env:DATABRICKS_CONFIG_PROFILE,
    [string]$Target = "dev"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$profileArgs = @()
if ($CliProfile) { $profileArgs = @("--profile", $CliProfile) }

Write-Host "==> Building frontend" -ForegroundColor Cyan
Push-Location frontend
npm run build
if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }
Pop-Location

Write-Host "==> Validating bundle" -ForegroundColor Cyan
databricks bundle validate -t $Target @profileArgs
if ($LASTEXITCODE -ne 0) { throw "Bundle validation failed" }

Write-Host "==> Deploying bundle (first run creates the Lakebase instance; this can take several minutes)" -ForegroundColor Cyan
databricks bundle deploy -t $Target @profileArgs
if ($LASTEXITCODE -ne 0) { throw "Bundle deploy failed" }

Write-Host "==> Starting app" -ForegroundColor Cyan
databricks bundle run matchmaker_app -t $Target @profileArgs
if ($LASTEXITCODE -ne 0) { throw "App start failed" }

databricks bundle summary -t $Target @profileArgs
