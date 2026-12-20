# Vacation Requests (Agent 02) — Agent Information & Restrictions

**Agent ID:** `agent_02` · **Directory:** `agents/vacation_requests` · **Route:** `/agents/vacation_requests` · **Display:** Leave Management (UI label)

## Identity & role

Autonomous AI Leave Management Agent. Plans/executes the *leave lifecycle only* — not payroll, attendance, or general HR. Business entitlement values are **not** set by engineering; they originate from HR-approved policy rows.

## Authoritative sources

- Architecture: `docs/AGENT_02_ARCHITECTURE_AND_IMPLEMENTATION_PLAN.md`
- Implementation truth: `docs/AGENT_02_IMPLEMENTATION_STATUS.md`
- Policy/ops: `docs/LEAVE_POLICY_CONFIG.md`, `docs/RUNBOOK_LEAVE_AGENT.md`
- Executable code: `backend/app/agents/agent_02/`

## Registration (real code)

- `agent_02` registered in catalog `backend/app/agents/catalog.py`; class `Agent02(BaseAgent)` in `backend/app/agents/agent_02/agent.py`, auto-registered via `__init_subclass__`.
- Callable through the platform: `POST /api/tasks {"agent_id":"agent_02", ...}` → `Agent02.execute`.

## Restrictions

- No hardcoded entitlement, holiday, or coverage values in source.
- No LLM claim trusted as fact; deterministic validation gates every write.
- No external calls except the Kilo Gateway (LLM explanation only) and SMTP (notifications), both behind explicit config.
- Never bypass the ledger; all balance mutations are ledger rows.
- The kill switch and `simulation` mode must never be removed to "make tests pass".

## Known limitations (honest)

- No production authentication/IdP integration in this repo snapshot (`AUTH_MODE=development` uses `X-Dev-*` headers for local testing only).
- PostgreSQL behaviour verified only on SQLite so far.
- SMTP delivery and gateway calls unverified.
- Company policy values: none approved in-repo.
