#!/bin/sh
set -eu

if [ ! -f "alembic.ini" ] || [ ! -d "alembic" ]; then
  echo "Error: alembic.ini or alembic/ directory is missing in the API image." >&2
  exit 1
fi

echo "Running Alembic migrations..."
python -m alembic upgrade head

exec python -m uvicorn app.main:app --host "${APP_HOST:-0.0.0.0}" --port "${APP_PORT:-8000}"
