# Consolidated API Examples (Week 04)

This reference separates **currently implemented endpoints** from **planned module contracts** being developed on sibling feature branches.

Base URLs:
- Local direct API: `http://127.0.0.1:8000`
- Local Compose Frontend Proxy: `http://127.0.0.1:3000/api`
- Staging HTTPS Proxy: `https://<staging-host>/api`

---

## 1. Implemented Endpoints (Available Now)

### Application Health Check

```bash
curl -s http://127.0.0.1:8000/health
```

Expected response (`200 OK`):

```json
{"status": "ok"}
```

### PostgreSQL Connectivity Health Check

```bash
curl -i http://127.0.0.1:8000/health/database
```

Expected response when PostgreSQL is reachable (`200 OK`):

```json
{"status": "ok"}
```

Expected response when PostgreSQL is unreachable or unconfigured (`503 Service Unavailable`):

```json
{"detail": "Database unavailable"}
```

### OpenAPI / Swagger Documentation

- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

---

## 2. Planned Module API Contracts (Pending Feature Branch Merges)

> **Status Note:** The routes below correspond to open team feature branches (`feature/auth`, `feature/market-data`, `feature/portfolio`, `feature/trading-engine`) and are **not yet registered** in `app/main.py` on this branch. Exact field names may adjust as those PRs are reviewed.

### Authentication (`feature/auth`)

```bash
# Register user
curl -X POST http://127.0.0.1:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"full_name": "Alex Trader", "email": "alex@example.com", "password": "StrongPassword!123"}'

# Login for JWT access token
curl -X POST http://127.0.0.1:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "alex@example.com", "password": "StrongPassword!123"}'
```

### Wallet & Portfolio (`feature/database-ledger`, `feature/portfolio`)

```bash
# Fetch wallet balance and portfolio holdings
curl -s http://127.0.0.1:8000/portfolio \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

### Simulated Trading Engine (`feature/trading-engine`)

```bash
# Submit simulated market/limit order (virtual funds only)
curl -X POST http://127.0.0.1:8000/orders \
  -H "Authorization: Bearer <ACCESS_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"symbol": "AAPL", "side": "BUY", "order_type": "MARKET", "quantity": "2.5"}'
```

### Market Data & WebSocket Streaming (`feature/market-data`)

```bash
# Fetch quote snapshot
curl -s "http://127.0.0.1:8000/market/quotes?symbol=BTC-USD"

# Connect to WebSocket price stream (via staging Nginx proxy)
# Example using wscat: npx wscat -c wss://<staging-host>/ws/prices
```
