# Vacation Requests (Agent 02) — Agent README

> **Status:** Implemented & tested, **not production-ready** (see `docs/AGENT_02_IMPLEMENTATION_STATUS.md`).
> Autonomous writes are disabled by default; HR must approve policy rows and the autonomy mode before any approval executes.

## Identity

- **Internal ID:** `agent_02` · **Directory:** `agents/vacation_requests` · **Route:** `/agents/vacation_requests` · **Display:** Leave Management (UI label)

## What it does

Autonomous, policy-bounded leave management:

1. Understands a natural-language leave request (via bounded LLM extraction; never trusts model facts).
2. Validates against effective, **HR-approved** company policy (fail-closed if none).
3. Checks team coverage, detects conflicting requests, and picks a feasible allocation using bounded LLM selection validated by a deterministic engine.
4. Executes only within autonomy mode (`simulation` default; `shadow`/`limited`/`controlled` after HR sign-off).
5. Posts to an append-only ledger; notifies via a durable outbox; records an immutable audit trail.

## What it is NOT

- Not a payroll, attendance, or HRIS system.
- Cannot invent company entitlement numbers. No policy ⇒ no approval (by design).
- Not a replacement for HR judgement on exceptions, appeals, or legal requirements.

## Key artifacts

| Concern | Location |
|---|---|
| Implementation plan | `docs/AGENT_02_ARCHITECTURE_AND_IMPLEMENTATION_PLAN.md` |
| Status / blockers | `docs/AGENT_02_IMPLEMENTATION_STATUS.md` |
| Policy configuration | `docs/LEAVE_POLICY_CONFIG.md` |
| Operations runbook | `docs/RUNBOOK_LEAVE_AGENT.md` |
| Backend code | `backend/app/agents/agent_02/` |
| Frontend page | `frontend/src/agents/vacation_requests/` |

## Frontend

The dedicated workspace lives in `frontend/src/agents/vacation_requests/` and is
routed from `frontend/src/js/app.js`. It includes a conversational assistant,
balance and history, team availability, HR review, appeals, and policy/autonomy
screens. All controls call the real API; authorization is enforced server-side.

## Testing

```bash
cd backend && python -m pytest -q -k leave
# opt-in live gateway smoke test:
RUN_KILO_LIVE_TESTS=1 python -m pytest tests/live -q
```
