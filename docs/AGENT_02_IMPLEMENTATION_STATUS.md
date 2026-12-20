# Agent 02 — Leave Management: Implementation Status

**Updated:** 2026-12-20 · **Branch:** `main` · Worktree intentionally left uncommitted.
**Architecture source:** `docs/AGENT_02_ARCHITECTURE_AND_IMPLEMENTATION_PLAN.md` (kept unchanged).

## Overall result

The remaining implementable work was completed. Agent 02 is now **integrated, live-LLM-verified, browser-verified, and security-tested**. It is **not production-ready**: company policy approval, a production IdP, a reachable PostgreSQL deployment, and a real SMTP provider are still external prerequisites. Autonomous writes remain disabled by default (`simulation` mode) and fail closed without an approved policy.

## Area-by-area status

| Area | Status | Evidence |
|---|---|---|
| Kilo Gateway | **LIVE VERIFIED** | `RUN_KILO_LIVE_TESTS=1 pytest tests/live -q` → 3 passed; real chat completion, live Agent 02 extraction, live bounded candidate selection. Model `kilo-auto/free` (a repo-evidenced identifier), endpoint `https://ai-gateway.kilo.ai/api/v1` (repo-evidenced). Key loaded from gitignored local env only; never printed. |
| Agent LLM workflow | **LIVE VERIFIED** | Live natural-language request through the real graph produced `simulated / autonomous_approval` with extracted dates and `policy_version`; simulation made no authoritative writes. |
| Decision safety | **UNIT TESTED** | `test_leave_llm.py`: invalid/malformed JSON, timeout, rate-limit, prompt injection, invalid candidate, secret-redaction; deterministic validator and authorization guard tests pass. |
| PostgreSQL | **BLOCKED** | PostgreSQL 16.13 is installed on :5432 but configured credentials fail authentication. An isolated `initdb` cluster on :55432 crashed (`0xC0000142`) after startup. No PostgreSQL migration/concurrency test was possible. SQLite concurrency/idempotency tests pass and are labelled as such. |
| Authentication | **SECURITY TESTED** (live IdP **BLOCKED**) | Production bearer verification supports JWKS (`PyJWKClient`, algorithms, rotation retry) and configured HS256 secret; signature, issuer, audience, expiry, nbf, subject verified; dev headers rejected in production; production startup fails closed without config. No real IdP details were supplied. |
| Leave policies | **IMPLEMENTED / fail-closed** | Effective dates, `approved` flag, version stamped on each decision; no illustrative policy active in production; real execution blocked without an approved policy. HR decisions listed in `LEAVE_POLICY_CONFIG.md`. |
| SMTP / outbox | **LIVE VERIFIED (sandbox)** | Real SMTP conversation to a local STARTTLS+AUTH LOGIN sandbox: connection, auth, message construction, correct recipient/sender, worker marked `DELIVERED`, no password in message. Real provider **BLOCKED** (no credentials). |
| Browser / UI | **BROWSER VERIFIED** | Real Chrome via Playwright: all 6 Agent 02 sections, employee and HR workflows, 4 viewports, RTL, responsive overflow checks, screenshots in `docs/evidence/agent02_ui/`. |
| Operations | **IMPLEMENTED / UNIT TESTED** | `/api/health/live`, `/api/health/ready` (DB, migrations, outbox, gateway/simulation, auth), `/api/agents/leave/metrics`, PII-free structured decision logs, worker heartbeat. No external monitoring destination → alerting **BLOCKED**. |
| Backup / restore | **BLOCKED** | No usable PostgreSQL deployment; procedure documented in the runbook but no restore test performed. |
| Platform compatibility | **INTEGRATION TESTED** | Full suite passes after all shared changes. |
| Rollout | **NOT STARTED** | Requires HR policy approval + IdP + Postgres + monitoring; simulation/shadow/kill switch implemented and tested. |

## Commands actually executed (this session)

| Command | Result |
|---|---|
| `pytest -q` | **318 passed, 4 skipped** (3 live-Kilo tests skipped by default; 1 pre-existing `.env` skip) |
| `pytest -q -k "leave or kilo"` | 75 passed, 3 skipped |
| `RUN_KILO_LIVE_TESTS=1 pytest tests/live -q` | **3 passed** |
| `pytest tests/integration/test_leave_smtp_delivery.py -q` | **1 passed** (real SMTP sandbox) |
| `alembic upgrade head` → `downgrade base` → `upgrade head` (SQLite, 2 revisions) | OK |
| `npm run build` | OK — 26 modules; CSS 45.74 kB (8.73 gzip), JS 154.96 kB (47.05 gzip) |
| Playwright browser QA | All sections/workflows passed; 4 viewports; RTL; screenshots captured |
| Performance check | navigation→ready 0.99 s; two API interactions 2.56 s; 249 DOM nodes |

## New files / changes in this phase

- `app/core/auth.py` (production JWKS/HS256 verification), `app/config/settings.py` (auth settings, `APP_ENV_FILE`)
- `tests/conftest.py` (Kilo credential isolation), `tests/live/test_kilo_gateway_live.py`, `tests/unit/test_leave_llm.py`, `tests/unit/test_leave_type_resolution.py`, `tests/integration/test_leave_smtp_delivery.py`
- Metadata readiness: `models/leave.py` heartbeat table, migration `9f4b2a1c7d30`, health endpoints, metrics endpoint
- LLM robustness: natural-language leave-type canonicalization in `graph.py`
- UI: full Agent 02 redesign in `frontend/src/agents/vacation_requests/`, shared `.app-main{min-width:0}` fix, evidence screenshots

## Secrets

Only `backend/.env` (gitignored) was modified locally. `backend/tests/unit/.env` was read for variable names and its value was injected without display. No key is in tracked source, tests, docs, screenshots, or Docker files. `git check-ignore` confirms both env files are ignored and untracked.
