# Company Agents Platform — Demo Environment Guide

Updated 2026-12-20. This describes a **fictional, development-only** demo
environment. No real employees, balances, policies or credentials are used.
Autonomous execution stays in `simulation` mode until an HR owner explicitly
changes it.

## 1. What was missing and what was added

| Gap | Demo data now provided |
|---|---|
| Development identities | `demo-employee`, `demo-hr`, `demo-admin` (selected in the Leave UI; `X-Dev-*` headers through the real auth pipeline) |
| Employees / teams / roles | Fictional company "Northwind Example Co.": 2 teams, 5 employees with developer / tech lead / HR operator / HR admin roles |
| Leave balances | Deterministic GRANT ledger entries per employee + reconciled summaries |
| Policies / calendars | Approved, effective-dated `DEMO DATA` annual & sick policies; coverage rules for both teams; two demo holidays |
| Leave requests / history | 7 requests: approved, in-progress, completed, rejected, human-review, alternative-proposed, cancelled — each with decision record and audit event |
| HR queue / appeals | One human-review request, one appeal, one cancellation, one delivered outbox event |
| Agent 01 | 8 built-in sample emails imported with deterministic analysis (no live LLM calls) |
| Agent 03 | 3 fictional complaints in the in-process store at demo startup |
| Agent 04 / 05 | No persistent store in these agents; documented demo inputs only (see §6) |
| Agent 06 | 2 fictional meeting analyses with decisions and action items |

All seeded rows are marked `DEMO DATA` via `source_system`, `demo_*` IDs,
`demo:` idempotency keys, `demo_seed` actor or `DEMO DATA` transcript prefix.

## 2. Start the demo

From the repository root:

```powershell
py scripts\run_development.py
```

The script:
1. Ensures the Python venv and npm dependencies exist.
2. Creates `backend/.env` from the example if missing.
3. Defaults `AUTH_MODE=development` and `DATABASE_URL=sqlite:///backend/data/demo_platform.db`
   (never overrides values you already set).
4. Runs `python -m alembic upgrade head`.
5. Runs `python seed_demo.py` (idempotent).
6. Starts Flask, the outbox worker and Vite.
7. Waits for `/api/health`.
8. Prints URLs and identities.

Manual equivalent:

```powershell
cd backend
$env:AUTH_MODE="development"
$env:DATABASE_URL="sqlite:///D:/Agent/backend/data/demo_platform.db"
python -m alembic upgrade head
python seed_demo.py                 # repeat-safe
python -m flask --app app run
# second terminal:
python -m app.services.leave_outbox_worker
# third terminal: cd frontend; npm run dev
```

Seeding refuses to run when `AUTH_MODE=production`:

```powershell
python seed_demo.py --reset            # delete only DEMO_DATA rows
python seed_demo.py --include-memory   # also seed Agent 03 in this process
```

Database used during verification: **SQLite** (`backend/data/demo_platform.db`).
PostgreSQL was not available for demo verification; see the implementation status.

## 3. Demo identities

| Identity | Employee | Roles | Can do |
|---|---|---|---|
| `demo-employee` | `demo_emp_001` | `employee` | Submit and view own leave requests, view balance and team availability, submit appeals |
| `demo-hr` | `demo_emp_004` | `hr_operator`, `hr_admin` | HR review queue, appeal decisions, policy versions, autonomy controls, metrics |
| `demo-admin` | `demo_emp_005` | `platform_admin` | Operational status/metrics only (no HR decisions) |

Select one in **Leave Management → Your identity (development)**: choose a demo
identity and click **Use identity**. The UI reloads and shows the active identity
and roles in the header. This uses the same `X-Dev-*` auth pipeline as any other
development request; no localStorage hand-editing is required. `demo-hr` carries
an independent approver value so autonomy changes pass the two-person rule.
These headers are rejected outright when `AUTH_MODE=production`.

## 4. Demo scenarios actually executed

**Agent 02** (Chrome/Playwright, disposable SQLite, `simulation` mode):
1. Opened `http://localhost:5173/#/agents/vacation_requests` as `demo-employee`.
2. Viewed balance/history (7 seeded requests), team availability (coverage graph).
3. Submitted a natural-language leave request through the real orchestrator;
   received `simulated / autonomous_approval` with policy version — no writes.
4. Verified unauthorized employee access to policies returned `403`.
5. Switched to `demo-hr`; HR queue displayed the seeded human-review request and appeal.
6. Recorded an appeal decision; queue updated.
7. Opened appeals and policy/autonomy views; confirmed `Mode: simulation`.
8. Re-seeded and refreshed — demo data persisted with no duplicates.

**Agent 01:** 8 seeded emails; dashboard shows ranked list and per-priority counts.
**Agent 03:** 3 seeded complaints in the in-process store at demo startup.
**Agent 06:** 2 seeded meetings with action items.
**Agents 04/05:** no persistence; no records to seed — use the documented inputs below.

## 5. Idempotency and reset

- `python seed_demo.py` can be run repeatedly; existing deterministic records are skipped.
- `python seed_demo.py --reset` deletes only `DEMO_DATA` rows (in FK-safe order)
  and preserves user-created records. It never drops the database.
- Tests: `python -m pytest tests/unit/test_demo_seed.py -q` (4 passed) verify
  idempotency, production refusal, identity permissions and safe reset.

## 6. Demo inputs for stateless agents

- **Agent 04 (CV & Role):** paste a CV such as *"Python developer, 5 years building Flask REST APIs and PostgreSQL services"* with job title *Backend Developer*, required skills `Python, Flask, PostgreSQL`. No data is persisted.
- **Agent 05 (New Employee):** placeholder slot; no demo scenario beyond catalog/orchestrator discovery.

## 7. Remaining limitations

- Agent 03's store is in-memory; demo complaints exist only in the Flask dev process. Gunicorn workers would each see their own copy.
- Live Kilo calls are available only if credentials are configured; seeded email analysis deliberately uses the deterministic engine.
- Real SMTP, production IdP and PostgreSQL are external dependencies not part of this demo.
