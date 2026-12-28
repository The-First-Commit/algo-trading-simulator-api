# Algorithmic Trading Simulator API

A FastAPI backend for simulated stock and cryptocurrency trading with virtual funds. No real orders are placed.

## Current progress — Week 1

- FastAPI application and PostgreSQL health checks.
- SQLAlchemy models: User, Wallet, Asset, Holding and Transaction.
- Exact decimal financial fields, balance and quantity constraints, and unique initial wallet credit.
- Versioned PostgreSQL schema via Alembic, including a trigger that rejects UPDATE, DELETE and TRUNCATE on transaction history.
- Automated unit tests and isolated live PostgreSQL migration tests in GitHub Actions.

JWT authentication, live prices, buy/sell services, portfolio aggregation, row-locking and WebSocket streams remain planned. Database rollback tests verify the database-layer foundation; they do not yet prove end-to-end trading concurrency.

## Run locally

Install Python 3.11+ and PostgreSQL. Create a database named `trading_simulator` and a dedicated login `trading_user` with permission to create tables in that database. Copy `.env.example` to `.env` and enter the local database settings and password. From the repository root in a virtual environment:

```bash
python -m pip install -r requirements-dev.txt
python -m alembic upgrade head
python -m alembic current
python -m uvicorn app.main:app --reload
```

Open [Swagger UI](http://127.0.0.1:8000/docs).

| Endpoint | Description |
|----------|-------------|
| GET /health | API process health (no database connection needed) |
| GET /health/database | PostgreSQL connectivity (HTTP 503 if unavailable) |

## Testing

```bash
python -m pytest -v
```

The normal suite skips the live migration tests unless explicitly enabled. The PostgreSQL migration verification workflow creates a fresh, disposable database named `trading_simulator_migration_test` and runs all tests. It verifies the real committed migration, ledger immutability, exact decimals, constraints and rollback. Never use a project or production database for integration tests.

## Structure

- `app/main.py` — API and health endpoints.
- `app/core/` — environment configuration and future authentication.
- `app/db/` — SQLAlchemy sessions.
- `app/models/` — financial domain models.
- `alembic/` — versioned PostgreSQL schema migrations.
- `app/api/`, `app/schemas/`, `app/services/` — routes, validation and business logic.
- `tests/` — unit and migration integration checks.

## Collaboration and security

Use a feature branch and submit a pull request with setup notes and testing evidence. The project lead reviews the changes before merge. Never commit the actual `.env` file or credentials. The append-only trigger protects against ordinary ledger mutations, not privileged database administrators who can change the schema.
