# Company Agent Platform — Run and Environment (Markdown)

Verified 2026-12-04: backend `pytest` → 20 passed; frontend `npm run build` → success.
Windows PowerShell commands below are the verified forms. (`RUN_AND_ENV.txt` is the plain-text twin.)

## Default Ports
Backend 5000 · Frontend 5173 · PostgreSQL 5432 · Redis 6379 · Nginx 80.

## Health Checks
- http://localhost:5000/api/health
- http://localhost:5000/api/orchestrator/status
- http://localhost:5000/api/agents

## 1. Verify Tools
```powershell
py --version
node --version
npm --version
```

## 2. Setup (creates .venv, installs deps, copies .env)
```powershell
cd D:\Agent
py scripts\check_environment.py
py scripts\setup.py
```

## 3. Run Backend
```powershell
cd D:\Agent\backend
.\.venv\Scripts\Activate.ps1
python -m flask --app app run --debug
```

## 4. Run Frontend
```powershell
cd D:\Agent\frontend
npm install
npm run dev
```

## 5. Run Both (single command)
```powershell
cd D:\Agent
py scripts\run_development.py
```

## 6. Tests
```powershell
cd D:\Agent\backend
.\.venv\Scripts\python.exe -m pytest -q
cd D:\Agent\frontend
npm run build
```

## 7. Access
- Dashboard: http://localhost:5173/#/
- Orchestrator: http://localhost:5173/#/orchestrator
- Agent page: http://localhost:5173/#/agents/email (also vacation_requests, customer_complaints, cv_role, new_employee, meeting)

## 8. Submit a Task
```powershell
Invoke-RestMethod -Method Post -ContentType "application/json" `
  -Body '{"agent_id":"agent_01","input":{}}' `
  -Uri "http://localhost:5000/api/tasks"
```
Placeholder agents return `pending_configuration` (expected, truthful).

## 9. Environment Variables
Copy `backend/.env.example` to `backend/.env`; never commit `.env`. Key vars: `FLASK_ENV`, `FLASK_DEBUG`, `SECRET_KEY`, `BACKEND_HOST`, `BACKEND_PORT`, `DATABASE_URL`, `REDIS_URL`, `KILO_GATEWAY_BASE_URL`, `KILO_GATEWAY_API_KEY`, `KILO_GATEWAY_MODEL`, `KILO_GATEWAY_TIMEOUT_SECONDS`. See `docs/ENVIRONMENT_GUIDE.md`.

## 10. Infrastructure
PostgreSQL + pgvector (optional; app reports `not_configured` without it), Redis (optional), Kilo Gateway (optional). Docker: `docker-compose up -d` (nginx.conf present).

## 11. Troubleshooting
- `ModuleNotFoundError: No module named 'app'` → run from `backend/` or set `PYTHONPATH=backend`.
- `ImportError: No module named 'langgraph'` → `pip install -r requirements.txt`.
- `pending_configuration` → expected (agents await owner specs).
- `404 agent_not_found` → use `agent_01`…`agent_06`.
- Frontend cannot reach backend → confirm Flask on :5000; Vite proxies `/api`.

## 12. Documentation Map
See root `README.md` §38 and `docs/TEAM_DEVELOPMENT_GUIDE.md`.