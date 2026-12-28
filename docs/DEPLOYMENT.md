# Deployment, Automation & Staging Guide (Weeks 02–03)

Container builds, Docker Compose orchestration, GitHub Actions CI, staging reverse proxy setup, secrets management, database migrations, health verification, and rollback procedures.

## 1. Container Builds & Compose Stack

### API Image (`Dockerfile`)
- Base: `python:3.11-slim`
- Runs as non-root `appuser`
- Installs `requirements.txt` and copies `alembic.ini`, `alembic/`, `app/`, and `scripts/entrypoint.sh`
- Built-in Python `HEALTHCHECK` against `http://127.0.0.1:8000/health`
- Entrypoint (`scripts/entrypoint.sh`) fails closed if `alembic.ini` or `alembic/` is missing and runs `python -m alembic upgrade head` before starting `uvicorn`

### Frontend Image (`frontend/Dockerfile`)
- Multi-stage build: `node:22-alpine` (`npm ci && npm run build`) -> `nginx:1.27-alpine`
- Serves static assets from `/usr/share/nginx/html` and proxies `/api/` and `/ws/` to `http://api:8000` via `frontend/nginx.conf`

### Run Full Stack Locally

```bash
cp .env.example .env
# Edit .env with a local DB_PASSWORD
docker compose up -d --build
```

Services started:
- `db` (`postgres:16-alpine`, published on localhost using `DB_PORT`, default `5432`)
- `api` (FastAPI on `8000`, waits for `db` `service_healthy`)
- `frontend` (Nginx + Vite bundle on `3000`, waits for `api` `service_healthy`)

## 2. GitHub Actions CI (`.github/workflows/ci.yml`)

Triggered on every push to `main`, `feature/**`, `chore/**`, `qa/**`, and on pull requests targeting `main`:

1. **`backend-tests`**:
   - Starts an isolated `postgres:16-alpine` service container and creates a separate disposable test database (`trading_simulator_test`).
   - Installs Python 3.11 and `requirements-dev.txt`.
   - Runs `python -m pytest -v` with `RUN_POSTGRES_TESTS=1` and `TEST_DB_NAME=trading_simulator_test` (using per-test isolated PostgreSQL schemas; never touches `trading_simulator`).
2. **`frontend-build`**:
   - Sets up Node.js 22 with `npm` lockfile caching (`frontend/package-lock.json`).
   - Runs `npm ci` and `npm run build` in `frontend/`.
3. **`container-validation`**:
   - Validates Docker Compose configuration and confirms the published development database port is bound to `127.0.0.1`.
   - Validates the merged staging config (`docker compose -f docker-compose.yml -f docker-compose.staging.yml config --format json`) to assert that `db`, `api`, and `frontend` publish **zero** host ports and only `proxy` exposes `80` and `443`.
   - Builds the frontend and API containers, starts `db` and `api`, verifies `scripts/entrypoint.sh` executes `alembic upgrade head` + `/health/database`, and verifies the actual committed Alembic revision, required financial database tables and enabled immutable ledger trigger.

## 3. Staging Environment Coordination Checklist (Week 03)

Before launching the staging preview, coordinate the following items with the project lead (`@zainan4935`):

- [ ] Provision target staging VM/host with Docker Engine and Docker Compose v2.
- [ ] Assign staging domain (e.g., `staging.example.com`) and point DNS `A`/`AAAA` record to staging host.
- [ ] Open firewall ports `80/tcp` (ACME/redirect) and `443/tcp` (HTTPS/WSS) only; keep `5432` and `8000` private to the Docker bridge network.
- [ ] Provision TLS certificates (`fullchain.pem`, `privkey.pem`) via Let's Encrypt / Certbot into `deploy/nginx/certs/` (or generate temporary self-signed certs via `scripts/generate-dev-certs.sh` for internal preview testing).
- [ ] Populate staging `.env` on the server (or inject via CI/CD GitHub Environment `staging` secrets) with strong generated secrets.

### Launch Staging Overlay

Requires **Docker Compose v2.24.4+** (needed for `ports: !reset []` merge clearing):

```bash
docker compose -f docker-compose.yml -f docker-compose.staging.yml up -d --build
```

`docker-compose.staging.yml` uses `ports: !reset []` to clear public host port bindings on `db`, `api`, and `frontend`, enforces required environment variables (`DB_PASSWORD`, `JWT_SECRET_KEY`, `CORS_ORIGINS`), and exposes only the TLS `proxy` (`deploy/nginx/staging.conf`) on ports `80` and `443`.

## 4. HTTPS, WebSocket Forwarding & CORS

### Reverse Proxy (`deploy/nginx/staging.conf`)
- **HTTP -> HTTPS:** Port `80` serves `/.well-known/acme-challenge/` and redirects all other traffic with `301` to HTTPS.
- **TLS & Security Headers:** Enforces `TLSv1.2`/`TLSv1.3` with `Strict-Transport-Security`, `X-Frame-Options`, `X-Content-Type-Options`, and `Referrer-Policy`.
- **WebSocket Forwarding (`/ws/`):** Uses HTTP/1.1 with `Upgrade $http_upgrade`, `Connection $connection_upgrade`, and `proxy_read_timeout 3600s` / `proxy_send_timeout 3600s` so long-lived price streams remain open.

### CORS Origins (`app/core/config.py`, `app/main.py`)
- Configured via `CORS_ORIGINS` (comma-separated origins, e.g., `https://staging.example.com`).
- `Settings.get_cors_origins_list()` strips whitespace and trailing slashes.
- `CORSMiddleware` disables `allow_credentials` automatically if `*` is ever supplied, preventing invalid wildcard+credentials browser configs.

### Secrets Management
Configure these secrets in GitHub Repository/Environment Secrets (`staging`) and on the host `.env` (never in Git):

| Secret | Generation / Source |
|---|---|
| `DB_PASSWORD` | `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
| `JWT_SECRET_KEY` | `python -c "import secrets; print(secrets.token_hex(32))"` |
| `CORS_ORIGINS` | Exact staging origin(s), e.g. `https://staging.example.com` |
| `MARKET_DATA_API_KEY` | External quote provider key from team lead |

## 5. Database Migrations Procedure

The initial PostgreSQL migration is committed. The API container applies pending migrations during startup. For subsequent migration releases:

1. **Take a pre-migration snapshot** before applying schema changes:
   ```bash
   docker exec algo-trading-db pg_dump -U trading_user -d trading_simulator -Fc > backup_$(date +%Y%m%d_%H%M%S).dump
   ```
2. **Apply pending migrations:**
   ```bash
   docker compose exec api python -m alembic upgrade head
   ```
3. **Verify current revision:**
   ```bash
   docker compose exec api python -m alembic current
   ```

## 6. Service Health Checks

Run after every deploy:

```bash
docker compose ps
curl -fsS https://<staging-host>/health
curl -fsS https://<staging-host>/health/database
```

Expected responses:
- `/health` -> `200 {"status": "ok"}`
- `/health/database` -> `200 {"status": "ok"}` (`503` indicates PostgreSQL unreachable or invalid credentials)

## 7. Rollback Procedure

If a staging release fails health checks or introduces regressions:

1. **Application Rollback (Code / Containers):**
   ```bash
   # Check out the previous known-good commit or tag
   git checkout <previous-known-good-sha-or-tag>
   docker compose -f docker-compose.yml -f docker-compose.staging.yml up -d --build
   ```
2. **Database Schema Rollback (if a migration ran):**
   - Review the downgrade operations and verify a recoverable backup before proceeding. The initial migration downgrade removes financial tables and must not be used as a routine rollback.
   - Preferred for minor reversible migration:
     ```bash
     docker compose exec api python -m alembic downgrade -1
     ```
   - Full snapshot restore (for destructive changes):
     ```bash
     docker compose stop api
     docker exec -i algo-trading-db pg_restore -U trading_user -d trading_simulator --clean --if-exists < backup_YYYYMMDD_HHMMSS.dump
     docker compose start api
     ```
3. **Re-verify:** Confirm `GET /health` and `GET /health/database` return HTTP `200` and inspect `docker compose logs --tail=100 api proxy`.
