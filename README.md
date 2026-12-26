# Algorithmic Trading Simulator API

A FastAPI, PostgreSQL, and SQLAlchemy backend (with standardized `./frontend` shell, Docker Compose stack, Nginx staging proxy, and GitHub Actions CI) for simulated stock and cryptocurrency trading with virtual funds. No real orders are placed.

## Repository Paths

- **Backend API (`.`):** `app/` (`main.py`, `core/`, `db/`, `models/`, `api/`, `schemas/`, `services/`), `tests/`, `requirements.txt`, `requirements-dev.txt`
- **Frontend App (`./frontend`):** Vite application shell (`src/`, `index.html`, `package.json`, `Dockerfile`, `nginx.conf`)
- **Deployment & Staging (`./deploy`, `./docker`, `./scripts`):** Reverse proxy configs, Postgres init SQL, and startup/cert scripts
- **Documentation (`./docs`):** Full setup, CI/CD, architecture, API examples, release notes, and demo recovery guides

## Quick Start

### Option 1: Docker Compose (Recommended)

```bash
cp .env.example .env
# Update DB_PASSWORD in .env
docker compose up -d --build
```

- Frontend shell: `http://127.0.0.1:3000`
- Swagger UI: `http://127.0.0.1:8000/docs`
- API Health: `GET http://127.0.0.1:8000/health`
- DB Health: `GET http://127.0.0.1:8000/health/database`

### Option 2: Local Python & Node Setup

Install Python 3.11+ and Node.js 20+/22+, then run:

```bash
# Backend
python -m pip install -r requirements-dev.txt
python -m pytest -v
python -m uvicorn app.main:app --reload

# Frontend (in another terminal)
cd frontend
npm ci
npm run dev
```

## Health Endpoints

| Endpoint | Description |
|---|---|
| `GET /health` | Application process health check (`200 {"status": "ok"}`) |
| `GET /health/database` | PostgreSQL connectivity check (`200` when healthy, `503` when unavailable) |

## Documentation Index

| Document | Scope |
|---|---|
| [Local Setup Guide](docs/LOCAL_SETUP.md) | Week 01: Paths, prerequisites, `.env.example`, local PostgreSQL container |
| [Deployment & Staging Guide](docs/DEPLOYMENT.md) | Weeks 02–03: Docker/Compose, GitHub Actions CI, HTTPS, WebSocket forwarding, CORS, secrets, migrations, rollback |
| [Architecture Overview](docs/ARCHITECTURE.md) | Week 04: System container flow, ledger ER diagram, CI/CD pipeline diagrams |
| [API Examples](docs/API_EXAMPLES.md) | Week 04: Implemented health endpoints and planned module API contracts |
| [Release Notes & Limitations](docs/RELEASE_NOTES.md) | Week 04: Pinned runtime versions, delivered items, known limitations |
| [Demo Startup & Recovery Runbook](docs/DEMO_RUNBOOK.md) | Week 04: One-command demo startup, verification, and troubleshooting |

## Collaboration & Security

Use feature branches (`feature/*`) and submit pull requests against `main` with test results and setup notes. Never commit `.env` files, database passwords, TLS private keys, or API secrets.
