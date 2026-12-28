# Demo Startup & Recovery Runbook (Week 04)

Quick-reference operational checklist for starting, verifying, resetting, and recovering a live demonstration environment.

## 1. Pre-Demo Checklist (5 Minutes Before Demo)

1. Confirm Docker Desktop / Docker Engine is running (`docker info`).
2. Ensure `.env` exists and `DB_PASSWORD` is configured. Copy `.env.example` only if `.env` does not already exist.
3. Verify ports `3000`, `5432`, and `8000` are free.

## 2. One-Command Demo Startup

```bash
# Linux / macOS / Git Bash
bash scripts/demo-up.sh
```

```powershell
# Windows PowerShell
.\scripts\demo-up.ps1
```

Manual equivalent:

```bash
docker compose up -d --build
```

## 3. Live Verification Steps

1. Check all containers are `Up` / `healthy`:
   ```bash
   docker compose ps
   ```
2. Verify API & Database health endpoints:
   ```bash
   curl -s http://127.0.0.1:8000/health
   curl -s http://127.0.0.1:8000/health/database
   ```
3. Open Frontend Status Dashboard: `http://127.0.0.1:3000`
4. Open Swagger UI: `http://127.0.0.1:8000/docs`
5. Verify the applied migration: `docker compose exec api python -m alembic current`.
6. Confirm the development database port is restricted to localhost.

## 4. Recovery & Troubleshooting Playbook

### Case A: `GET /health/database` returns HTTP `503`
- **Cause:** `.env` missing `DB_PASSWORD`, or `db` container still initializing, or port `5432` conflict with a host PostgreSQL service.
- **Recovery:**
  ```bash
  docker compose logs --tail=50 db api
  docker compose restart api
  ```

### Case B: Port `5432`, `8000`, or `3000` Already in Use
- **Recovery:** Override ports in `.env` (`DB_PORT=5433`, `APP_PORT=8001`, `FRONTEND_PORT=3001`) and restart:
  ```bash
  docker compose up -d
  ```

### Case C: Clean Database Reset Between Demo Runs
- **Warning:** Deletes all local database rows in the `postgres_data` volume. Use only for an explicitly disposable demo environment after confirming there is no data that needs to be preserved.
- **Recovery:**
  ```bash
  docker compose down -v
  docker compose up -d --build
  ```

### Case D: Fallback Without Docker (Local Python + Vite)
If Docker fails during a demo, launch directly from local runtimes:

```bash
# Terminal 1 (API)
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2 (Frontend)
cd frontend && npm run dev
```

*(Note: `/health` will return HTTP `200`; `/health/database` requires a running local PostgreSQL instance matching `.env`.)*
