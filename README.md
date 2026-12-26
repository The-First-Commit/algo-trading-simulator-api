# Algorithmic Trading Simulator API

A FastAPI backend for simulated stock and cryptocurrency trading with virtual funds. No real orders are placed.

## Run locally

Install Python 3.11+ and run these commands from the repository root in a virtual environment:

    python -m pip install -r requirements-dev.txt
    python -m pytest -q
    python -m uvicorn app.main:app --reload

Open [Swagger UI](http://127.0.0.1:8000/docs). GET /health returns HTTP 200 and {"status":"ok"}. This checks the API process only. No database or credentials are required yet.

## Structure

- app/main.py assembles the API. Put routes in app/api and validation in app/schemas.
- app/core holds configuration and authentication. Use app/db for sessions and app/models for persistent records.
- app/services holds business logic and external integrations.
- tests holds automated checks.

## Planned features

JWT authentication, PostgreSQL and SQLAlchemy ledgers, live quotes, simulated orders, portfolio valuation and WebSocket price updates are not implemented yet.

Use decimal amounts and lock account rows before checking balances. Commit cash, holdings and ledger changes in one transaction. Verify rollback and concurrent orders against PostgreSQL.

## Collaboration

Use a feature branch and submit a pull request with setup notes and the related issue. The project lead handles testing and bug fixes before merge. Never commit secrets or local environment files.
## PostgreSQL Database Setup

The application uses PostgreSQL with SQLAlchemy ORM
and the Psycopg database driver.

### Database Configuration

1. Create a PostgreSQL database named `trading_simulator`.
2. Create a dedicated database user named `trading_user`.
3. Copy `.env.example` to `.env`.
4. Configure your local database password.
5. Install the required dependencies.

```bash
python -m pip install -r requirements-dev.txt
```

### Health Endpoints

| Endpoint | Description |
|----------|-------------|
| GET /health | Application health check |
| GET /health/database | PostgreSQL connectivity check |

The database health endpoint returns HTTP 503 when
the database is unavailable.

### Testing

```bash
python -m pytest -v
```

### Security

Never commit the actual `.env` file or database credentials
to version control.