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
---

## 13. Email Agent (agent_01) — macOS / zsh

The Email Agent runs inside the existing backend. No extra service is required: it uses
PostgreSQL when `DATABASE_URL` is reachable and otherwise falls back to
`backend/data/email_agent.db` (SQLite), which the API reports as `sqlite (local fallback)`.

### 13.1 Install and run
```bash
cd ~/Companies-Agents/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m flask --app app run --debug
```

Second Terminal for the dashboard:
```bash
cd ~/Companies-Agents/frontend
npm install
npm run dev
```

Open http://localhost:5173/#/agents/email and press **Load sample emails**.

### 13.2 Exercise the API
```bash
curl -s -X POST http://localhost:5000/api/agents/email/samples \
  -H 'Content-Type: application/json' -d '{"process": true}' | python3 -m json.tool
curl -s http://localhost:5000/api/agents/email/stats | python3 -m json.tool
curl -s "http://localhost:5000/api/agents/email/ranked?limit=5" | python3 -m json.tool
curl -s -X POST http://localhost:5000/api/tasks -H 'Content-Type: application/json' \
  -d '{"agent_id":"agent_01","input":{"action":"stats"}}' | python3 -m json.tool
```

### 13.3 Import your own email
```bash
curl -s -X POST http://localhost:5000/api/agents/email/emails \
  -H 'Content-Type: application/json' \
  -d '{"sender":"manager@company.com","subject":"Contract signature needed","body":"Please sign the contract by tomorrow 4 PM so payroll is not delayed.","process":true}' \
  | python3 -m json.tool
```

### 13.4 Tests
```bash
cd ~/Companies-Agents/backend
python -m pytest -q          # 76 passed
```

### 13.5 Optional: real LLM
Fill `KILO_GATEWAY_BASE_URL`, `KILO_GATEWAY_API_KEY`, `KILO_GATEWAY_MODEL` in `backend/.env`.
Without them the agent uses its deterministic engine and each record says
`engine: heuristic`, `llm_status: not_configured`.

### 13.6 Note on requirements
`langchain` is pinned to `1.4.10`: the previously listed `1.5.2` is not published on
PyPI, so `pip install -r requirements.txt` failed before this change.
