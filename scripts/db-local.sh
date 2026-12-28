#!/usr/bin/env bash
set -euo pipefail

# Start only the isolated local PostgreSQL container and wait until healthy.
if [ ! -f .env ]; then
  echo "Notice: .env not found. Copying .env.example to .env for local defaults."
  cp .env.example .env
fi

echo "Starting local PostgreSQL container..."
docker compose up -d db

echo "Waiting for PostgreSQL health check..."
until [ "$(docker inspect --format='{{.State.Health.Status}}' algo-trading-db 2>/dev/null || echo 'starting')" = "healthy" ]; do
  sleep 2
done

echo "PostgreSQL container is healthy and ready on localhost:${DB_PORT:-5432}."
