
# Algorithmic Trading Simulator API

A full-stack stock and cryptocurrency trading simulation project built with FastAPI, PostgreSQL, SQLAlchemy, and Vite.

The platform uses virtual funds for simulated trading. No real financial transactions or market orders are executed.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | FastAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Frontend | Vite |
| Testing | Pytest |
| Containerization | Docker and Docker Compose |
| Reverse Proxy | Nginx |
| CI/CD | GitHub Actions |
| Authentication | JWT (Planned) |

## Current Development Progress

### Completed Database Foundation

- FastAPI application structure.
- Environment-based database configuration.
- PostgreSQL connection and health endpoint.
- User, Wallet, Asset, Holding and Transaction models.
- Decimal-based financial precision.
- Database integrity constraints.
- Prevention of negative wallet balances.
- Prevention of duplicate initial wallet credits.
- Alembic database migrations.
- Immutable transaction ledger.
- PostgreSQL integration and rollback tests.

### DevOps and Frontend Foundation

- Docker backend container.
- Vite frontend starter application.
- Docker Compose configuration.
- GitHub Actions CI workflows.
- Nginx staging configuration.
- Environment-based CORS configuration.
- Deployment and architecture documentation.

Combined database and DevOps integration is currently under verification.

## Repository Structure

```text
algo-trading-simulator-api/
├── .github/workflows/
├── alembic/
├── app/
│   ├── api/
│   ├── core/
│   ├── db/
│   ├── models/
│   ├── schemas/
│   ├── services/
│   └── main.py
├── deploy/
├── docker/
├── docs/
├── frontend/
├── scripts/
├── tests/
├── .env.example
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── docker-compose.staging.yml
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

## Getting Started

### Option 1: Local Development

Requirements:

- Python 3.11 or later
- PostgreSQL
- Node.js 22 (for frontend development)
- Git

Create a PostgreSQL database named `trading_simulator` and a dedicated database user named `trading_user` with appropriate schema permissions.

Copy `.env.example` to `.env` and configure your local database credentials.

Install dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Apply database migrations:

```bash
python -m alembic upgrade head
python -m alembic current
```

Start the backend:

```bash
python -m uvicorn app.main:app --reload
```

Start the frontend in a separate terminal:

```bash
cd frontend
npm ci
npm run dev
```

### Option 2: Docker Compose

Install Docker and Docker Compose.

Configure the `.env` file before starting the containers.

```bash
docker compose up -d --build
docker compose ps
```

The backend container applies Alembic migrations during startup.

## Application URLs

| Service | URL |
|---|---|
| Swagger API Documentation | http://127.0.0.1:8000/docs |
| Application Health | http://127.0.0.1:8000/health |
| Database Health | http://127.0.0.1:8000/health/database |
| Docker Frontend | http://127.0.0.1:3000 |
| Vite Development Frontend | http://127.0.0.1:5173 |

## Implemented API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Application health check |
| GET | `/health/database` | PostgreSQL connectivity check |

The database health endpoint returns HTTP 503 when the database is unavailable.

## Database Integrity

Financial values use Decimal and PostgreSQL NUMERIC columns.

Database constraints prevent:

- Negative balances and asset quantities.
- Duplicate holdings.
- Invalid transaction amounts.
- Duplicate initial wallet credits.
- Invalid asset references.

The PostgreSQL ledger trigger rejects UPDATE, DELETE and TRUNCATE operations on transaction history.

This protects against ordinary ledger mutations but does not prevent privileged database administrators from changing the database schema.

## Automated Testing

Run the test suite:

```bash
python -m pytest -v
```

Coverage includes:

- Database models.
- Financial integrity constraints.
- API health endpoints.
- Decimal precision.
- Ledger immutability.
- Database rollback.
- PostgreSQL migration verification.
- CORS configuration.

Live PostgreSQL tests require explicitly configured disposable test databases. Never execute migration integration tests against the normal project database or a production database.

GitHub Actions provides isolated PostgreSQL verification, frontend builds and container validation.

## Documentation

| Document | Description |
|---|---|
| [Local Setup](docs/LOCAL_SETUP.md) | Local development configuration |
| [Deployment Guide](docs/DEPLOYMENT.md) | Docker, staging, HTTPS and deployment |
| [Architecture](docs/ARCHITECTURE.md) | System architecture and database design |
| [API Examples](docs/API_EXAMPLES.md) | Implemented and planned API contracts |
| [Release Notes](docs/RELEASE_NOTES.md) | Development status and limitations |
| [Demo Runbook](docs/DEMO_RUNBOOK.md) | Application startup and troubleshooting |

## Development Roadmap

### Week 1 — Financial Modeling and Authentication

- [x] FastAPI architecture
- [x] PostgreSQL configuration
- [x] Financial database models
- [x] Database migrations
- [x] Ledger integrity tests
- [ ] JWT authentication
- [ ] Registration and login APIs

### Week 2 — Market Data Integration

- [ ] External financial API integration
- [ ] Asynchronous pricing service
- [ ] Price caching
- [ ] Rate-limit and error handling

### Week 3 — Trading Engine

- [ ] Buy and sell operations
- [ ] Atomic trading transactions
- [ ] Wallet row locking
- [ ] Concurrency testing
- [ ] Portfolio aggregation

### Week 4 — Real-Time Features and Quality Assurance

- [ ] WebSocket price streaming
- [ ] Full trading dashboard
- [ ] End-to-end testing
- [ ] Deployment verification
- [ ] Final documentation

## Collaboration and Security

- Develop features using separate Git branches.
- Submit Pull Requests with meaningful commits and testing evidence.
- Review and test changes before merging into main.
- Never commit `.env` files, passwords, TLS private keys or API secrets.
- Use disposable databases for integration tests.
- Maintain an accurate contribution and review history.
