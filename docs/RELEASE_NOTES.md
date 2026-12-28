# Release Notes & Known Limitations ? Week 1 Integration Checkpoint

## 1. Component & Image Versions

| Layer | Component | Pinned / Declared Version | Source |
|---|---|---|---|
| Backend Runtime | Python | `3.11` (`python:3.11-slim`) | `Dockerfile`, `.github/workflows/ci.yml` |
| Web Framework | FastAPI | `>=0.115,<1` | `requirements.txt` |
| ASGI Server | Uvicorn | `>=0.30,<1` | `requirements.txt` |
| ORM | SQLAlchemy | `>=2.0,<3` | `requirements.txt` |
| Migrations | Alembic | `>=1.13,<2` | `requirements.txt`, `alembic.ini`, `alembic/env.py` |
| DB Driver | Psycopg (`psycopg[binary]`) | `>=3.2,<4` | `requirements.txt` |
| Settings | Pydantic Settings | `>=2.5,<3` | `requirements.txt` |
| Database | PostgreSQL | `16-alpine` (`postgres:16-alpine`) | `docker-compose.yml`, `.github/workflows/ci.yml` |
| Frontend Build | Node.js / Vite | Node `22-alpine`, Vite `^6.0.11` | `frontend/Dockerfile`, `frontend/package.json` |
| Reverse Proxy | Nginx | `1.27-alpine` (`nginx:1.27-alpine`) | `frontend/Dockerfile`, `docker-compose.staging.yml` |
| Compose Engine | Docker Compose | `v2.24.4+` (for `!reset []`) | `docker-compose.staging.yml` |
| Test Tooling | pytest / httpx | `pytest>=8,<10`, `httpx>=0.27,<0.29` | `requirements-dev.txt` |

## 2. Delivered on `feature/devops-docs`

- Standardized backend (`.`) and frontend (`./frontend`) repository paths and `.env.example`.
- Local PostgreSQL container setup (`docker-compose.yml`, `docker/postgres/init.sql`, `scripts/db-local.*`).
- Production-style API (`Dockerfile` with `alembic.ini` + `alembic/` and fail-closed `scripts/entrypoint.sh`) and Frontend (`frontend/Dockerfile`, `frontend/nginx.conf`) container builds.
- GitHub Actions CI pipeline (`.github/workflows/ci.yml`) testing backend against a disposable `trading_simulator_test` DB + isolated per-test schemas, building the frontend, asserting zero leaked staging host ports via `ports: !reset []`, and running live container Alembic migration checks.
- Staging HTTPS + WebSocket Nginx reverse proxy (`deploy/nginx/staging.conf`, `docker-compose.staging.yml`) and environment-driven `CORSMiddleware` (`app/core/config.py`, `app/main.py`).
- Consolidated documentation (`README.md`, `docs/LOCAL_SETUP.md`, `docs/DEPLOYMENT.md`, `docs/ARCHITECTURE.md`, `docs/API_EXAMPLES.md`, `docs/DEMO_RUNBOOK.md`).

## 3. Integration Improvements

- Added PostgreSQL ledger migration regression tests.
- Strengthened negative balance and duplicate initial credit tests.
- Verified committed database migrations using Docker CI.
- Restricted published PostgreSQL development access to localhost.
- Preserved staging proxy-only port exposure.
- Added automated database port security verification.

## 4. Known Limitations

1. **Feature Routers Pending Merge:** `app/main.py` currently exposes `/health` and `/health/database`. Authentication (`feature/auth`), market data (`feature/market-data`), portfolio (`feature/portfolio`), and trading engine (`feature/trading-engine`) endpoints are not yet merged into `main`.
2. **Database Migration Foundation:** The committed initial migration `fa0f95be3f5d` is available, including financial integrity constraints and the immutable transaction ledger trigger. Container CI verifies the committed migration, database tables and trigger status.
3. **Frontend Starter Shell:** `./frontend` currently provides a Vite health-monitoring starter shell ready to be expanded with full trading UI views.
4. **Staging Host Provisioning:** `docker-compose.staging.yml` and `deploy/nginx/staging.conf` are ready for deployment on Compose v2.24.4+, while live staging VM, DNS domain, and CA-signed TLS certificates require coordination with the project lead.
5. **Local Verification Scope:** Windows hosts without Docker Desktop cannot execute `docker compose` or live PostgreSQL tests locally until Docker/PostgreSQL is installed; CI executes all tests and container migrations automatically on Ubuntu runners.
