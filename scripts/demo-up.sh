#!/usr/bin/env bash
set -euo pipefail

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env from .env.example"
fi

echo "Building and starting full demo stack..."
docker compose up -d --build

echo "Waiting for API database health check..."
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:${APP_PORT:-8000}/health/database >/dev/null 2>&1; then
    echo "Demo ready!"
    echo "  Frontend: http://127.0.0.1:${FRONTEND_PORT:-3000}"
    echo "  API Docs: http://127.0.0.1:${APP_PORT:-8000}/docs"
    echo "  Health:   http://127.0.0.1:${APP_PORT:-8000}/health/database"
    exit 0
  fi
  sleep 2
done

echo "API failed to become healthy. Recent logs:"
docker compose logs --tail=50 api db
exit 1
