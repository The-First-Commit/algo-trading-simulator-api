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

Models implemented on `feature/database-ledger` (`User`, `Wallet`, `Asset`, `Holding`, `Transaction`):

```mermaid
erDiagram
    USERS ||--|| WALLETS : "owns (uq_wallets_user_id)"
    WALLETS ||--o{ HOLDINGS : "holds (uq_holdings_wallet_asset)"
    ASSETS ||--o{ HOLDINGS : "referenced by"
    WALLETS ||--o{ TRANSACTIONS : "ledger history"
    ASSETS ||--o{ TRANSACTIONS : "traded asset (nullable for INITIAL_CREDIT)"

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
    ASSETS {
        uuid id PK
        string symbol
        string name
        string asset_type "STOCK | CRYPTO"
        string exchange
        string quote_currency "USD"
        boolean is_active
        datetime created_at
    }
    HOLDINGS {
        uuid id PK
        uuid wallet_id FK "RESTRICT"
        uuid asset_id FK "RESTRICT"
        numeric quantity "Numeric(24,8) >= 0"
        numeric cost_basis "Numeric(24,8) >= 0"
        datetime created_at
    }
    TRANSACTIONS {
        uuid id PK
        uuid wallet_id FK "RESTRICT"
        uuid asset_id FK "RESTRICT (nullable)"
        string transaction_type "INITIAL_CREDIT | BUY | SELL"
        numeric quantity "Numeric(24,8)"
        numeric unit_price "Numeric(24,8)"
        numeric total_amount "Numeric(24,8) > 0"
        datetime created_at
    }
```

## 3. CI/CD Pipeline Flow

```mermaid
flowchart TD
    Push["Push / Pull Request to main"] --> Backend["Job: backend-tests (Python 3.11 + Disposable trading_simulator_test DB)"]
    Push --> FrontendBuild["Job: frontend-build (Node 22 + npm ci + vite build)"]
    Backend --> Containers["Job: container-validation (Staging !reset port check + Compose DB/API + Alembic smoke)"]
    FrontendBuild --> Containers
```
