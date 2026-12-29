# Trading Simulator API Examples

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

### Registration: `POST /auth/register`

Example JSON (local demo credentials only):

```json
{"full_name": "Demo Trader", "email": "demo@example.com", "password": "Demo-only-long-password!"}
```

HTTP 201 returns public user and wallet objects. The wallet starts with USD 10000 in simulated funds; the decimal balance is serialized as a string. User, wallet and initial credit are committed atomically. No password or password hash is included.

Duplicate email returns HTTP 409; invalid input returns HTTP 422. User-supplied initial balances are rejected.

### Login: `POST /auth/login`

```json
{"email": "demo@example.com", "password": "Demo-only-long-password!"}
```

HTTP 200 example response:

```json
{"access_token": "<ACCESS_TOKEN>", "token_type": "bearer", "expires_in": 1800}
```

Invalid credentials and inactive accounts return HTTP 401. The expiry shown is the default, in seconds.

### Protected profile: `GET /auth/me`

```bash
curl -s http://127.0.0.1:8000/auth/me -H "Authorization: Bearer <ACCESS_TOKEN>"
```

HTTP 200 returns the public user profile. Missing or invalid tokens and inactive accounts return HTTP 401.

### Authentication security and testing

- Registration uses Argon2 password hashing and a minimum password length of 15 characters.
- HS256 access tokens use an environment-based signing key and expire in 30 minutes by default.
- Store a random 64-character hexadecimal `JWT_SECRET_KEY` only in the ignored `.env`; never publish JWTs or real credentials.
- Use HTTPS when deployed outside localhost.
- Local PostgreSQL registration, login and profile smoke tests passed. Concurrent registration is verified using the disposable migration CI database.
- Refresh tokens, token revocation and advanced login rate limiting are not implemented yet.

---
## 2. Planned Module API Contracts (Pending Feature Branch Merges)

> **Status Note:** The routes below correspond to open team feature branches (`feature/market-data`, `feature/portfolio`, `feature/trading-engine`) and are **not yet registered** in `app/main.py` on this branch. Exact field names may adjust as those PRs are reviewed.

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
