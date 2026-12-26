# Start only the isolated local PostgreSQL container and wait until healthy.
$ErrorActionPreference = "Stop"

if (-not (Test-Path ".env")) {
    Write-Host "Notice: .env not found. Copying .env.example to .env for local defaults."
    Copy-Item ".env.example" ".env"
}

Write-Host "Starting local PostgreSQL container..."
docker compose up -d db

$maxAttempts = 30
for ($i = 0; $i -lt $maxAttempts; $i++) {
    $status = docker inspect --format='{{.State.Health.Status}}' algo-trading-db 2>$null
    if ($status -eq "healthy") {
        Write-Host "PostgreSQL container is healthy and ready."
        exit 0
    }
    Start-Sleep -Seconds 2
}

Write-Error "Timed out waiting for algo-trading-db to become healthy."
exit 1
