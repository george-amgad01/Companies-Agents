# Email Agent (`agent_01`) — Implementation Report

**Repository:** `Companies-Agents` · **Branch:** `feature/email-agent` · **Date:** 2026-12-06
**Status:** implemented, tested and connected to the existing dashboard.

---

## 1. What was built

The Email Agent now lives inside the existing project at `backend/app/agents/agent_01/`, keeps the
`BaseAgent` contract, is still registered as `agent_01` (slot 1 of 6), and is reachable through the
existing central orchestrator and the existing `/agents/email` frontend route. No second project,
no duplicate agent, no competing orchestrator, no new framework.

Two responsibilities, as specified:

**A. Summarisation** — subject, sender, main topic, a short summary, main points, important
dates/deadlines, the required action, and whether a reply is needed. English and Arabic.

**B. Priority classification and ranking** — CRITICAL / HIGH / MEDIUM / LOW for every email, with
the evidence behind the decision, a 0-100 score, a confidence value, and a full ranking (priority
first, then nearest deadline, then recency).

Priority is decided from weighted evidence, not keywords: deadline proximity, whether an action is
requested, whether a reply is expected, the sender's role, business-impact terms, and time-pressure
wording, offset by negative signals for newsletters, announcements and routine meetings. A bare
"urgent" is recorded as a signal and then explicitly discounted; the stored explanation says so.

---

## 2. Files created

| File | Purpose |
|---|---|
| `backend/app/agents/agent_01/agent.py` (rewritten) | `BaseAgent` subclass, 10 actions, structured errors |
| `backend/app/agents/agent_01/service.py` | import → analyse → persist → rank workflow |
| `backend/app/agents/agent_01/llm.py` | Kilo Gateway call, JSON extraction, Pydantic validation, one repair retry, labelled fallback |
| `backend/app/agents/agent_01/prompts.py` | system + user prompts (English/Arabic instructions) |
| `backend/app/agents/agent_01/analyzer.py` | deterministic engine (used when the model is unavailable) |
| `backend/app/agents/agent_01/priority.py` | weighted scoring, thresholds, explanation builder |
| `backend/app/agents/agent_01/deadlines.py` | date / relative / weekday / Arabic deadline extraction |
| `backend/app/agents/agent_01/text.py` | quote + signature stripping, sentence splitting, extractive summary |
| `backend/app/agents/agent_01/schemas.py` (rewritten) | Pydantic input, analysis, LLM-output contract, priority models |
| `backend/app/agents/agent_01/samples.py` | eight realistic sample emails |
| `backend/app/agents/agent_01/tools.py` (rewritten) | declared tools with the permission each needs |
| `backend/app/models/email.py` | SQLAlchemy model for table `email_agent_emails` |
| `backend/app/repositories/email_repository.py` | persistence, duplicate prevention, ranking, stats, honest status |
| `backend/app/api/routes/email_agent.py` | Flask blueprint under `/api/agents/email` |
| `backend/app/api/schemas/email.py` | request schemas for the API |
| `frontend/src/js/components/email-agent-dashboard.js` | live dashboard: stats, filters, ranked list, detail panel, import |
| `backend/tests/unit/test_email_deadlines.py` | 8 tests |
| `backend/tests/unit/test_email_summarization.py` | 5 tests |
| `backend/tests/unit/test_email_priority.py` | 7 tests |
| `backend/tests/unit/test_email_repository.py` | 7 tests |
| `backend/tests/unit/test_email_llm_fallback.py` | 6 tests |
| `backend/tests/unit/test_email_agent_execute.py` | 9 tests |
| `backend/tests/integration/test_email_agent_api.py` | 13 tests |
| `docs/EMAIL_AGENT_REPORT.md` | this report |

## 3. Files modified

| File | Change |
|---|---|
| `backend/app/agents/catalog.py` | `agent_01` slot: `implementation_status="ready"`, real description, capabilities, input/output schema, permissions |
| `backend/app/agents/__init__.py` | `load_agent_implementations()` imports each agent module so `BaseAgent` registration actually happens |
| `backend/app/__init__.py` | registers the Email Agent blueprint, loads agent modules, creates the agent's tables at startup (a DB outage does not stop the app) |
| `backend/app/config/settings.py` | `EmailAgentSettings` (DB override, SQLite fallback, LLM switch) read from env |
| `backend/app/orchestration/graph_builder.py` | propagates an agent-reported error to `failed`, keeps `pending_configuration` routing for unimplemented slots |
| `backend/app/orchestration/orchestrator.py` | loads agent modules before building the graph; `/api/health` now reports the real database and Kilo Gateway status instead of a hardcoded `not_configured` |
| `frontend/src/js/api/api.js` | Email Agent API methods |
| `frontend/src/js/views/agent-page.js` | renders the live Email dashboard on `/agents/email`, JSON form for the other five slots |
| `frontend/src/js/profiles.js` | Email profile copy (was TBD) |
| `frontend/src/css/style.css` | dashboard styles (badges, stats, list/detail layout) |
| `backend/tests/integration/test_api_integration.py`, `backend/tests/orchestration/test_agent_catalog.py`, `backend/tests/orchestration/test_orchestrator_routing.py` | updated where they asserted `agent_01` was a placeholder (its status is now `ready`) |
| `backend/requirements.txt`, `backend/pyproject.toml` | `langchain` pinned `1.5.2` → `1.4.10`: **1.5.2 is not published on PyPI, so `pip install -r requirements.txt` failed outright before this change** |
| `backend/.env.example` | Email Agent variables |
| `README.md`, `RUN_AND_ENV.md`, `RUN_AND_ENV.txt`, `docs/API_CONTRACTS.md`, `docs/IMPLEMENTATION_STATUS.md`, `agents/email/*`, `backend/app/agents/agent_01/{README,AGENT_CONTRACT,IMPLEMENTATION_PLAN}.md` | documentation updated to the implemented state |
| `.gitignore` | `backend/data/` (the SQLite fallback file is never committed) |

## 4. Database changes

- New table `email_agent_emails` (SQLAlchemy, created at startup, idempotent). The `email_agent_`
  prefix guarantees no existing project table is touched, renamed or overwritten.
- Columns: `email_id` (public id), `email_key` (unique, duplicate prevention), `message_id`,
  `thread_id`, sender fields, recipient, subject, body, `received_at`; analysis: `summary`,
  `main_topic`, `key_points` (JSON), `deadlines` (JSON), `next_deadline_at`, `next_deadline_days`,
  `required_action`, `reply_required`, `priority`, `priority_score`, `priority_explanation`,
  `priority_signals` (JSON), `confidence`, `language`, `engine`, `llm_status`, `content_missing`;
  bookkeeping: `processing_status`, `processing_error`, `processing_attempts`, `rank`, timestamps.
- Uniqueness: `email_key` (provider `message_id`, else a SHA-256 content fingerprint) and `email_id`.
  Importing the same email twice returns it in `duplicates` and does not process it again.
- Dialect: PostgreSQL (`DATABASE_URL`) when reachable, otherwise a local SQLite file
  (`backend/data/email_agent.db`). Which one is active is always reported by
  `GET /api/agents/email/status` — never assumed.

## 5. APIs implemented

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/agents/email/status` | agent, database and LLM readiness |
| GET | `/api/agents/email/stats` | totals + per-priority counts |
| GET | `/api/agents/email/emails` | list (`priority`, `status`, `q`, `limit`, `ranked`) |
| POST | `/api/agents/email/emails` | import one email / a list / `{"emails": [...]}` |
| GET | `/api/agents/email/emails/{id}` | full processing details |
| GET | `/api/agents/email/emails/{id}/summary` | summary view |
| GET | `/api/agents/email/emails/{id}/priority` | priority, explanation, confidence, signals |
| POST | `/api/agents/email/emails/{id}/process` | process / reprocess (`{"force": true}`) |
| POST | `/api/agents/email/process` | process named emails or every pending one |
| GET | `/api/agents/email/ranked` | ranked emails (`priority`, `limit`) |
| POST | `/api/agents/email/analyze` | summarise + classify without storing |
| POST | `/api/agents/email/samples` | import the sample set |

Errors are consistent: `validation_error` (400), `email_not_found` (404), `database_unavailable` /
`database_error` (503), `internal_error` (500). The same work is available through the existing
orchestrator: `POST /api/tasks {"agent_id":"agent_01","input":{"action":"stats"}}`.

## 6. Tests performed and actual results

Command: `cd backend && python -m pytest -q`
Result: **76 passed** (20 pre-existing + 56 new), verified twice — once in the working venv and once
in a clean venv built only from `backend/requirements.txt`.

| Test file | Tests | Covers |
|---|---|---|
| `tests/unit/test_email_deadlines.py` | 8 | ISO date, month name + time, day-first numeric, relative "tomorrow", "within 48 hours", weekday, Arabic "غدا", no-deadline case |
| `tests/unit/test_email_summarization.py` | 5 | summary words are a subset of the email's own words (nothing invented), quoted history ignored, empty body flagged, Arabic analysis, topic + action detection |
| `tests/unit/test_email_priority.py` | 7 | every sample level, "urgent" alone is not enough, deadline + impact raise to CRITICAL, newsletter stays LOW, meeting stays MEDIUM, explanation + confidence always present, thresholds |
| `tests/unit/test_email_repository.py` | 7 | idempotent import, fingerprint dedupe, invalid email rejected, analysis persisted, explicit reprocess, ranking order, stats |
| `tests/unit/test_email_llm_fallback.py` | 6 | not-configured / error / invalid JSON / invalid priority all fall back and are labelled; valid gateway JSON is used and labelled; fenced JSON accepted |
| `tests/unit/test_email_agent_execute.py` | 9 | BaseAgent metadata + registration, status, process one, import → process → rank → stats, invalid input, unknown action, missing id, analyse-without-persist |
| `tests/integration/test_email_agent_api.py` | 13 | every endpoint, duplicates, 400/404 paths, ranked + filters, batch processing, all four priorities present in the sample set, misleading-urgency email is LOW, dashboard field contract, orchestrator route, frontend client contract |
| pre-existing suites | 20 | still green after the shared-code changes |

Frontend: `npm run build` → succeeds (14 modules, 30.8 kB JS).

### Live run (real Flask + real Vite, not a test client)

8 sample emails imported and processed through the HTTP API:

| Rank | Priority | Score | Subject | Deadlines | Required action | Reply |
|---|---|---|---|---|---|---|
| 1 | CRITICAL | 84 | CRITICAL: production database outage, customer portal is down | today (0.0d) | Please confirm within the hour who is taking the incident… | yes |
| 2 | CRITICAL | 80 | تسليم مشروع مقرر الذكاء الاصطناعي | اليوم (0.0d); يوم الخميس (5.0d) | برجاء إرسال تقرير المشروع النهائي وتسليم الكود… | yes |
| 3 | HIGH | 74 | Need the Q4 status report by tomorrow morning | by tomorrow (0.85d) | Please include the delivery risks and the hiring plan. | yes |
| 4 | MEDIUM | 51 | Invitation: sprint planning, Thursday 11:00 (Zoom) | by Wednesday (3.0d); on Thursday (4.0d) | Please RSVP by Wednesday so we can book the room. | yes |
| 5 | MEDIUM | 48 | Invoice INV-2291 for December, payment due in 12 days | in 12 days (12.0d) | Please confirm receipt of this invoice… | yes |
| 6 | LOW | 4 | Office closed for the winter holiday | December 24 (19.0d); January 2 (28.0d) | none | no |
| 7 | LOW | 0 | This week in AI: five tools worth trying | none | none | no |
| 8 | LOW | 0 | URGENT: your exclusive offer expires soon!!! | none | none | no |

`/api/agents/email/stats` after that run: `{"total_emails":8,"processed":8,"pending":0,"failed":0,
"critical":2,"high":1,"medium":2,"low":3}`.

Two behaviours worth calling out:

- **Misleading urgency (rank 8).** The subject shouts `URGENT` and the body says "last chance".
  It is classified **LOW**, and the stored explanation names the discount: promotional content with
  no deadline, no requested action and no business impact for the reader. Its marketing "today" is
  not treated as a deadline at all.
- **A real deadline is not the same as urgency (ranks 6 and 7).** The holiday notice has calendar
  dates but requires no action, so it stays LOW; the newsletter's "until Friday" is marketing
  wording, so it produces no deadline.

## 7. Requirement → implementation map

| Spec requirement | Where |
|---|---|
| Read incoming emails, summarise, identify sender/topic/dates/action/reply | `analyzer.py`, `text.py`, `deadlines.py`, `llm.py` |
| Preserve information without inventing details | deterministic summary is extractive only (tested as a word-subset); the model path is validated with Pydantic and discarded if it does not fit |
| English + Arabic | `text.detect_language`, Arabic deadline patterns, Arabic keywords in priority and action detection |
| Four priorities with explanation and confidence | `priority.py`, stored per email |
| Rank by priority, then deadline, then recency | `EmailRepository.recompute_ranks` |
| Do not treat "urgent" as sufficient evidence | `URGENCY_ONLY_WORDS` / `keyword_only` branch, surfaced in the explanation |
| Use the existing Kilo Gateway, no hardcoded keys | `app/integrations/kilo_gateway` only; keys from env |
| Structured JSON output with validation | `LLMEmailAnalysis` + one repair retry |
| Safe handling when the LLM is unavailable | falls back to the deterministic engine, records `engine` and `llm_status`; never fabricates |
| Persist the listed fields, no duplicate processing, no overwriting existing tables | `models/email.py`, `repositories/email_repository.py`, `email_agent_` prefix |
| Backend API for the listed capabilities | `api/routes/email_agent.py` |
| Dashboard connected to the real backend, no separate dashboard | existing `/agents/email` page + `email-agent-dashboard.js` |
| Email input without Gmail credentials | import API + dashboard import panel + sample set; nothing is sent or deleted |
| Tests for the listed scenarios | the seven test files above |
| Registered as `agent_01`, `/agents/email` works | catalog slot + `BaseAgent` registration + orchestrator test |

## 8. Required environment variables

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `DATABASE_URL` | no | local PostgreSQL URL | used when reachable |
| `EMAIL_AGENT_DATABASE_URL` | no | — | override used only by the Email Agent |
| `EMAIL_AGENT_ALLOW_SQLITE_FALLBACK` | no | `true` | allow the local SQLite file when PostgreSQL is unreachable |
| `EMAIL_AGENT_SQLITE_PATH` | no | `backend/data/email_agent.db` | fallback file |
| `EMAIL_AGENT_LLM_ENABLED` | no | `true` | set `false` to force the deterministic engine |
| `KILO_GATEWAY_BASE_URL`, `KILO_GATEWAY_API_KEY`, `KILO_GATEWAY_MODEL` | for LLM use | empty | the project's existing gateway credentials |

No secret is hardcoded anywhere.

## 9. Remaining limitations (stated plainly)

1. **No email provider is connected.** Emails are imported (API, dashboard, or the sample set);
   nothing is fetched from a mailbox, and nothing is ever sent, deleted, archived or modified.
2. **The live Kilo Gateway call was not exercised** — no credentials exist in this environment. The
   LLM path is covered by tests with a stubbed gateway (success, malformed JSON, invalid priority,
   transport error, fenced JSON). With credentials configured it uses the same client the rest of
   the platform uses.
3. **PostgreSQL was not exercised.** The agent ran against SQLite. The PostgreSQL path uses the same
   SQLAlchemy model and `psycopg2` from `requirements.txt`; `docker-compose up -d postgres` then
   `DATABASE_URL=... python -m flask --app app run` is the untested-in-this-environment path.
4. **Priority is a heuristic** (or the model's judgement) — an aid for triage, not an authority.
   Weights are in `priority.py` and are easy to tune.
5. The project's platform-level `check_permissions` hook is still a no-op (pre-existing); the agent
   declares `email:read`, `email:analyze`, `email:store` but nothing enforces them yet.
6. The platform task store remains in memory (pre-existing), so orchestrator task history does not
   survive a restart. Email analyses do, because they are stored in the database.

## 10. Exact commands

Setup (macOS, zsh):

```bash
cd ~/Companies-Agents/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m flask --app app run --debug
```

Second Terminal, for the dashboard:

```bash
cd ~/Companies-Agents/frontend
npm install
npm run dev
```

Then open <http://localhost:5173/#/agents/email> and press **Load sample emails**.

Prove it from the command line:

```bash
curl -s -X POST http://localhost:5000/api/agents/email/samples \
  -H 'Content-Type: application/json' -d '{"process": true}' | python3 -m json.tool
curl -s http://localhost:5000/api/agents/email/stats | python3 -m json.tool
curl -s "http://localhost:5000/api/agents/email/ranked?limit=5" | python3 -m json.tool
curl -s -X POST http://localhost:5000/api/tasks -H 'Content-Type: application/json' \
  -d '{"agent_id":"agent_01","input":{"action":"stats"}}' | python3 -m json.tool
```

Import one email of your own:

```bash
curl -s -X POST http://localhost:5000/api/agents/email/emails \
  -H 'Content-Type: application/json' \
  -d '{"sender":"manager@company.com","subject":"Contract signature needed","body":"Please sign the contract by tomorrow 4 PM so payroll is not delayed.","process":true}' \
  | python3 -m json.tool
```

Tests:

```bash
cd ~/Companies-Agents/backend
python -m pytest -q          # 76 passed
```

Reset the local database at any time: delete `backend/data/email_agent.db` and restart the backend.
