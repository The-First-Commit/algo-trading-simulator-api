# System Architecture (Week 04)

Overview of runtime components, reverse-proxy routing, database ledger entities, and CI/CD automation.

## 1. Runtime & Staging Request Flow

```mermaid
flowchart LR
    Client["Browser / Trading Client"] -->|HTTPS :443 / WSS :443| Proxy["Nginx Staging Proxy (deploy/nginx/staging.conf)"]
    Proxy -->|"/"| Frontend["Frontend Container (Vite Static + Nginx :80)"]
    Proxy -->|"/api/*, /health*"| API["FastAPI Backend (uvicorn app.main:app :8000)"]
    Proxy -->|"/ws/* (Upgrade)"| API
    API -->|SQLAlchemy + Psycopg :5432| DB[("PostgreSQL 16 (trading_simulator)")]
```

## 2. Database Ledger Entity Model

Current models implemented on `feature/database-ledger` (`User`, `Wallet`) and planned downstream domain models:

```mermaid
erDiagram
    USERS ||--|| WALLETS : "owns (uq_wallets_user_id)"
    USERS {
        uuid id PK
        string full_name
        string email UK "ck_users_email_lowercase"
        string password_hash
        boolean is_active
        datetime created_at
    }
    WALLETS {
        uuid id PK
        uuid user_id FK "RESTRICT"
        numeric balance "Numeric(24,8) >= 0"
        string currency "USD"
        datetime created_at
    }
```

## 3. CI/CD Pipeline Flow

```mermaid
flowchart TD
    Push["Push / Pull Request to main"] --> Backend["Job: backend-tests (Python 3.11 + PostgreSQL 16 Service)"]
    Push --> FrontendBuild["Job: frontend-build (Node 22 + npm ci + vite build)"]
    Backend --> Containers["Job: container-validation (Compose config + Docker builds)"]
    FrontendBuild --> Containers
```
