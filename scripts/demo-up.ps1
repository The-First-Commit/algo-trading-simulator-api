# Build and launch the complete demo stack on Windows PowerShell
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example"
}

Write-Host "Building and starting full demo stack..."
docker compose up -d --build

$appPort = if ($env:APP_PORT) { $env:APP_PORT } else { "8000" }
$frontendPort = if ($env:FRONTEND_PORT) { $env:FRONTEND_PORT } else { "3000" }

for ($i = 0; $i -lt 30; $i++) {
    try {
        $resp = Invoke-RestMethod -Uri "http://127.0.0.1:$appPort/health/database" -TimeoutSec 2
        if ($resp.status -eq "ok") {
            Write-Host "Demo ready!"
            Write-Host "  Frontend: http://127.0.0.1:$frontendPort"
            Write-Host "  API Docs: http://127.0.0.1:$appPort/docs"
            Write-Host "  Health:   http://127.0.0.1:$appPort/health/database"
            exit 0
        }
    } catch {
        Start-Sleep -Seconds 2
    }
}

Write-Host "API failed to become healthy. Collecting recent logs..."
docker compose logs --tail=50 api db
exit 1
