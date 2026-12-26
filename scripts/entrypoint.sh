#!/bin/sh
set -eu

# Run Alembic migrations automatically once migrations are added.
if [ -f "alembic.ini" ] && [ -d "alembic" ]; then
  echo "Running Alembic migrations..."
  python -m alembic upgrade head
fi

exec python -m uvicorn app.main:app --host "${APP_HOST:-0.0.0.0}" --port "${APP_PORT:-8000}"
