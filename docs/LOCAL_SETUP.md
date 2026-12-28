# Local Development Setup Guide (Week 01)

Standardized local setup, repository path conventions, environment configuration, and local PostgreSQL container workflow.

## 1. Standardized Repository Paths

| Component | Canonical Path | Purpose |
|---|---|---|
| Backend API | `.` (`app/`, `tests/`) | FastAPI application, SQLAlchemy models, Pydantic settings, pytest suite |
| Frontend Web App | `./frontend` | Vite frontend workspace, Nginx container build, static bundle (`dist/`) |
| Deployment Configs | `./deploy` | Reverse proxy configs (`deploy/nginx/staging.conf`) and local cert directory |
| Container Init SQL | `./docker/postgres` | PostgreSQL container entrypoint SQL (`init.sql`) |
| Automation Scripts | `./scripts` | Container entrypoint, local DB startup, TLS cert generation, demo runner |
| CI Workflows | `./.github/workflows` | Automated tests and builds (`ci.yml`) |
| Documentation | `./docs` | Setup, deployment, architecture, API examples, release notes, demo runbook |

> **Compatibility Note:** Keep backend modules at repository root (`app/`, `tests/`) rather than moving into a subfolder so all active feature branches (`feature/auth`, `feature/database-ledger`, `feature/market-data`, `feature/portfolio`, `feature/trading-engine`, `qa/testing-and-bugfixes`) merge cleanly without import breakage.

## 2. Prerequisites

Install the following tools before running locally:

| Tool | Required Version | Verification Command |
|---|---|---|
| Python | 3.11+ | `python --version` |
| Node.js & npm | Node 20 LTS / 22 LTS + npm 10+ | `node --version && npm --version` |
| PostgreSQL | 16 (via Docker recommended, or local install) | `psql --version` or `docker --version` |
| Docker & Compose | Docker Engine + Compose v2 | `docker compose version` |

## 3. Environment Configuration (`.env.example`)

Copy `.env.example` to `.env` before starting services:

```bash
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Key variables defined in `.env.example`:

- **Paths:** `BACKEND_PATH=.`, `FRONTEND_PATH=./frontend`
- **Runtime & CORS:** `APP_ENV`, `APP_HOST`, `APP_PORT`, `FRONTEND_PORT`, `LOG_LEVEL`, `CORS_ORIGINS`
- **Database:** `DB_HOST`, `DB_PORT`, `DB_NAME` (`trading_simulator`), `DB_USER` (`trading_user`), `DB_PASSWORD`
- **Auth & Market Data Placeholders:** `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `MARKET_DATA_API_KEY`
- **Frontend Vite Variables:** `VITE_API_BASE_URL`, `VITE_WS_URL`

> **Security Rule:** `.gitignore` ignores `.env` and `.env.*` (except `.env.example`). Never commit real passwords, JWT signing keys, or API keys.

### Alignment with `DATABASE_URL` (Durga / Alembic Compatibility)

`app/core/config.py` builds the PostgreSQL URL safely from `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, and `DB_PASSWORD` (`postgresql+psycopg`). If any module or Alembic script expects a single `DATABASE_URL` environment variable (as explored in `solo/development`), construct it with matching values:

```text
DATABASE_URL=postgresql+psycopg://trading_user:<DB_PASSWORD>@localhost:5432/trading_simulator
```

## 4. Local PostgreSQL Container Setup

Start only the isolated PostgreSQL container (`postgres:16-alpine`):

```bash
# Linux / macOS / Git Bash
bash scripts/db-local.sh
```

```powershell
# Windows PowerShell
.\scripts\db-local.ps1
```

Or directly via Docker Compose:

```bash
docker compose up -d db
docker compose ps db
```

Verify the PostgreSQL database accepts connections:

```bash
docker exec -it algo-trading-db pg_isready -U trading_user -d trading_simulator
```

The published PostgreSQL container port is restricted to `127.0.0.1`. Other containers connect through Docker's internal network. If PostgreSQL is already installed locally on port 5432, configure a different host port in `.env` before starting Docker.

## 5. Run Backend & Frontend Locally

### Backend API

```bash
python -m venv .venv
# Activate venv:
#   Linux/macOS: source .venv/bin/activate
#   Windows:     .venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m alembic upgrade head
python -m alembic current
python -m pytest -v
python -m uvicorn app.main:app --reload
```

Open Swagger UI at `http://127.0.0.1:8000/docs` and check:
- `GET /health` -> `200 {"status": "ok"}`
- `GET /health/database` -> `200 {"status": "ok"}` (when PostgreSQL is running and `.env` is configured) or `503 {"detail": "Database unavailable"}`

### Running PostgreSQL Integration Tests Safely

`tests/test_postgres_integration.py` never drops tables from your normal `DB_NAME` (`trading_simulator`). To run live PostgreSQL integration tests locally, create a dedicated disposable test database (e.g., `trading_simulator_test`) and set `TEST_DB_NAME`:

```bash
TEST_DB_NAME=trading_simulator_test RUN_POSTGRES_TESTS=1 python -m pytest -v
```

If `TEST_DB_NAME` is unset or matches `DB_NAME`, the test suite **fails closed** with a `RuntimeError`.

### Frontend Dev Server

```bash
cd frontend
npm ci
npm run dev
```

Vite serves the frontend shell on `http://localhost:5173` and proxies `/api/*` and `/ws/*` to `http://localhost:8000`.
