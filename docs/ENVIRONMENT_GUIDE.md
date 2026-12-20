# Company Agent Platform — Environment Guide

**Status:** Verified 2026-12-04 against `backend/app/config/settings.py`, `backend/.env.example`, `frontend/vite.config.js`.

## 1. Backend variables (`backend/.env.example` → `backend/.env`)

| Variable | Required | Default | Description |
|---|---|---|---|
| FLASK_ENV | No | development | Flask environment |
| FLASK_DEBUG | No | true | Debug mode |
| SECRET_KEY | No | dev-secret-change-me | Flask secret key (change in prod) |
| BACKEND_HOST | No | 0.0.0.0 | Bind host |
| BACKEND_PORT | No | 5000 | Backend port |
| API_BASE_URL | No | http://localhost:5000 | Public API base URL |
| FRONTEND_URL | No | http://localhost:5173 | Frontend URL |
| DATABASE_URL | No | postgresql+psycopg2://…@localhost:5432/company_agent | PostgreSQL URL |
| REDIS_URL | No | redis://localhost:6379/0 | Redis URL |
| REDIS_ENABLED | No | true | Redis required flag |
| KILO_GATEWAY_BASE_URL | No | — | Kilo Gateway base URL |
| KILO_GATEWAY_API_KEY | No | — | Kilo Gateway API key |
| KILO_GATEWAY_MODEL | No | — | Default model |
| KILO_GATEWAY_TIMEOUT_SECONDS | No | 30 | Request timeout (s) |

Loading: `settings.AppSettings.from_env()` reads `os.getenv`; `get_settings()` is `lru_cache`d. `KILO_GATEWAY_*` present + base_url + api_key ⇒ `configured = True`.

## 2. Frontend configuration
Vite proxies `/api → http://localhost:5000` (`vite.config.js`). Optional `<html data-api-base-url="…">` overrides the API base. No frontend `.env` required in the foundation.

## 3. Setup
1. `py scripts\check_environment.py` — verify Python/Node/npm.
2. `py scripts\setup.py` — create `.venv`, install backend + frontend deps, copy `.env.example → .env`.
3. Fill `KILO_GATEWAY_*` when available (optional).

## 3b. Agent 02 additions (2026-12-20)

| Variable | Purpose | Required in production |
|---|---|---|
| `AUTH_MODE` | `development` (X-Dev-* headers) or `production` | Yes — must be `production` |
| `AUTH_JWKS_URL` / `AUTH_JWT_SECRET` | Production bearer verification; startup fails closed without one | Yes (one of them) |
| `AUTH_ISSUER`, `AUTH_AUDIENCE`, `AUTH_ALGORITHMS` | Claim validation for JWKS deployments | As provided by IdP |
| `AUTH_CLOCK_SKEW_SECONDS` | exp/nbf tolerance (default 30) | No |
| `APP_ENV_FILE` | Optional explicit local env file path (no absolute path in tracked source; process env wins) | No |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_EMAIL`, `SMTP_PASSWORD` | Leave/outbox notifications | Yes, for delivery |
| `LEAVE_AGENT_DATABASE_URL`, `LEAVE_OUTBOX_INTERVAL_SECONDS` | Leave DB override / worker cadence | No |

Live Kilo smoke tests are opt-in: `RUN_KILO_LIVE_TESTS=1 python -m pytest tests/live -q`.
The key is read from a gitignored local env file; it is never printed or committed.

## 4. Required infrastructure
- **PostgreSQL + pgvector** (default `localhost:5432`) — app starts without it, reports `database: not_configured`.
- **Redis** (default `localhost:6379`) — optional; reports `redis: not_configured`.
- **Kilo Gateway** — optional; reports `kilo_gateway: not_configured`.
- Docker: `docker-compose up -d postgres redis` (note: full compose also needs `nginx.conf`, currently missing — see gap analysis).

## 5. Graceful degradation (verified)
- Missing Kilo Gateway creds → `kilo_gateway: not_configured`, no fake LLM.
- Missing DB/Redis → `not_configured`; app still starts.
- Placeholder agents → `pending_configuration` (truthful).

## 6. Security rules
- `.env` is gitignored; never commit real credentials.
- `.env.example` contains placeholders only.
- Secrets are never printed in logs or API responses.
- In production, `SECRET_KEY` must be set (`core/security.require_secret_key()` enforces this if called).

## 7. Verification commands
```powershell
# Backend tests
cd D:\Agent\backend; .\.venv\Scripts\python.exe -m pytest -q
# Frontend build
cd D:\Agent\frontend; npm run build
# Health
Invoke-RestMethod http://localhost:5000/api/health
```

## 8. Current environment state (observed)
`.venv` present; `frontend/node_modules` present; `backend/.env` present (copy of example). Backend tests 16/16 pass; frontend build succeeds.