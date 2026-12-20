# Agent 02 — Leave Management: Implementation Status

**Date:** 2026-12-19 · **Branch:** `main` · **Companion doc:** `docs/AGENT_02_ARCHITECTURE_AND_IMPLEMENTATION_PLAN.md`

## Bottom line

Agent 02 went from a placeholder to a runnable, registry-integrated, policy-bounded
Leave Management Agent — with a real frontend, a full domain layer, and 300+ passing
backend tests. It is **implemented and unit/integration/API-tested**, **not production-ready**:
no approved company policy, no production identity provider, no PostgreSQL verification,
and autonomy defaults to `simulation` (no writes).

Statuses used below: **IMPLEMENTED** (code complete + tests pass) · **INTEGRATED** (works
through the real platform path) · **VERIFIED** (verified against a real external dependency) ·
**BLOCKED** (needs a company/external decision or credential) · **NOT DONE**.

| Phase | Status | Evidence / blocker |
|---|---|---|
| 0 — Platform readiness | IMPLEMENTED, PARTIAL | `AgentState.context`, `execute_with_context()`, `core/auth.py`, `core/permissions.py`, Agent02 fails closed without a principal; regression 297→304 pass; production identity provider NOT integrated |
| 1 — Domain foundation | IMPLEMENTED + tested | alembic migration `0001`; models, repository, ledger, calendar, policy engine |
| 2 — Decision foundation | IMPLEMENTED + tested | `decision.py`, validator, execution engine; `simulation` default so no writes without explicit enablement |
| 3 — Conflict resolution | IMPLEMENTED + tested | feasibility enumeration, scoring, tie-break; bounded LLM selection validated; LLM calls mocked in tests |
| 4 — Conversational agent | IMPLEMENTED + tested | internal LangGraph in `graph.py`; bound to `execute_with_context`; Kilo Gateway NOT configured (see blockers) |
| 5 — Reliability & security | PARTIAL | auth, permissions, outbox, idempotency, audit done + tested; appeals + override tested; **outbox worker process smoke-tested (claims, schedules retries, records `attempts=1`/`last_error` when SMTP absent)**; real SMTP delivery unverified |
| 6 — Frontend & ops | IMPLEMENTED, NOT RUNTIME-VERIFIED | leave page built and wired into SPA; production build passes; **not exercised in a browser** |
| 7 — Rollout | NOT STARTED | requires approved policy + production IdP + ops evidence |

## What exists today

- **Internal LangGraph** (`app/agents/agent_02/graph.py`): understand → validate → authorize → load policy/calendar → balance → coverage → conflict → validate → execute; agent's own private graph, entered only through `Agent02.execute`.
- **Policy engine** (`policy.py`): effective-dated policies, eligibility, max days, holidays/weekmask; refuses to approve without an *approved* policy row.
- **Ledger** (`ledger.py` + `leave_ledger` table): append-only GRANTED/RESERVED/CONSUMED/RELEASED/REVERSAL; balance is derived; correction = new rows.
- **Calendar** (`calendar.py`): weekmask, holidays, leap-aware; business-day duration.
- **Conflict engine** (`conflict.py`): feasible-set enumeration, weighted scoring, reproducible tie-break; bounded LLM selection with deterministic fallback only when explicitly enabled.
- **Execution service** (`execution.py`): transactional approve/reject/cancel/appeal/modify with idempotency keys and audit + outbox rows.
- **API**: `/api/agents/leave/*` (submit, list, detail, modify, cancel, balance, availability, review queue, appeals, policies, autonomy toggle, status, outbox).
- **Frontend**: dedicated Leave Management page (Assistant, Balance & History, Team availability, HR review, Policy & autonomy), hash-routed like the rest of the SPA.
- **Outbox worker** (`app/services/leave_outbox_worker.py`): lease-claim delivery loop, wired as a Docker service.

## Commands and results actually run

| Command | Result |
|---|---|
| `python -m pytest -q` | **304 passed**, 1 skipped (needs `.env`) |
| `python -m pytest tests/unit/test_leave_* -q` + integration | all pass |
| `alembic upgrade head` / `downgrade base` (SQLite) | OK |
| `npm run build` (frontend) | OK — 26 modules |
| PostgreSQL-backed concurrency test | **NOT RUN** (Docker unavailable in this environment) |
| SMTP notification delivery | **NOT RUN** (no relay configured; worker smoke test showed honest failure recording) |
| Kilo Gateway live call | **NOT RUN** (not configured; mocked in tests) |

## Files

- Backend domain: `backend/app/agents/agent_02/{agent,graph,state,schemas,config,policy,calendar,availability,ledger,conflict,decision,execution,llm,prompts,tools}.py`
- Persistence: `backend/app/models/leave.py`, `backend/app/repositories/leave_repository.py`, `backend/migrations/`, `backend/alembic.ini`
- Platform: `backend/app/core/{auth,permissions}.py`, `backend/app/orchestration/{state,orchestrator,graph_builder}.py`, `backend/app/api/routes/leave_agent.py`
- Worker: `backend/app/services/leave_outbox_worker.py`
- Frontend: `frontend/src/agents/vacation_requests/*`, wired in `app.js`, `profiles.js`, `api.js`
- Tests: `backend/tests/{unit,integration}/test_leave_*`, `tests/leave_fixtures.py`

## Explicitly NOT done / blockers (must not be claimed as complete)

1. **Approved company policy does not exist in the repo.** Default mode is
   `simulation`; the agent cannot grant leave until HR/legal approve policy rows.
2. **Production identity provider** is not integrated; `AUTH_MODE=development` uses
   `X-Dev-*` headers for local testing only. `production` requires a signed bearer token.
3. **PostgreSQL verification** (row-lock contention, `SKIP LOCKED`, index coverage) not run — no Postgres available.
4. **SMTP delivery** unverified; notifications are enqueued but not proven delivered.
5. **Browser-level test of the leave page** not performed (build passes only).
6. **Alembic migrations not applied anywhere except ephemeral SQLite test DBs.**
7. Backup/restore, monitoring, alerting, and rollback drills: **not done**.

## How to run (local)

```bash
cd backend
pip install -r requirements.txt        # includes alembic
python -m alembic upgrade head         # creates leave_* tables
python -m flask --app app run          # AUTH_MODE=development by default
# separate terminal: python -m app.services.leave_outbox_worker
cd ../frontend && npm install && npm run dev
```
