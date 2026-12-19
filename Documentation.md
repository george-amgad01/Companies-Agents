# Company Agents Platform — Technical Documentation

> This document describes the platform **as it actually exists after the audit and fixes of 2026-12-19**. It is a developer handoff, not a feature wish-list. Features that are only planned, blocked by configuration, or implemented as placeholders are explicitly labelled as such. The companion QA report is `AGENT_AUDIT_AND_INTEGRATION_REPORT.md`; both files agree on the final status.

---

## 1. Project Overview

The Company Agents Platform is a **single Flask application** that exposes six specialist "agents" behind one central orchestrator and one shared agent contract. It is not six separate applications. Users interact with a vanilla-JavaScript single-page frontend (Vite build) that discovers agents from the backend catalog, lets them submit tasks, and renders results and task status.

Key architectural facts (verified in source):

- **One orchestrator**: `CentralOrchestrator` in `backend/app/orchestration/orchestrator.py`. Agents must not create another.
- **One registry**: `AgentRegistry` in `backend/app/orchestration/agent_registry.py`, with six slots sourced from the authoritative catalog.
- **One base class / state type**: `BaseAgent` (`backend/app/agents/base/base_agent.py`) and `AgentState` (`backend/app/orchestration/state.py`).
- **One authoritative catalog**: `backend/app/agents/catalog.py` maps stable IDs `agent_01`…`agent_06` to names, directories, routes and status.
- **One LLM gateway**: `KiloGatewayClient` (`backend/app/integrations/kilo_gateway/__init__.py`). No direct provider calls exist.
- **LangGraph** genuinely builds and compiles the workflow (`graph_builder.py`); LangChain is installed but not used in code.
- **Persistence** is split: the platform task store is in-memory (per process); the Email and Meeting agents own real SQLAlchemy tables with SQLite fallback.

```mermaid
flowchart TD
    U[User / Browser] --> FE[Vanilla JS SPA - Vite]
    FE -->|Fetch /api/*| API[Flask REST API - blueprints]
    API --> ORCH[CentralOrchestrator]
    ORCH --> REG[AgentRegistry - 6 catalog slots]
    ORCH --> G[LangGraph StateGraph]
    G --> N1[intake -> validate -> check_permissions -> prepare -> dispatch]
    N1 --> AGT{agent node per slot}
    AGT --> BA[BaseAgent.execute]
    BA --> SVC[Shared services: repositories, Kilo Gateway, SMTP, deadline utils]
    AGT --> CR[collect_result -> update_status]
    API --> RESP[JSON response]
    RESP --> FE
```

The six agents are: Email (`agent_01`), Vacation Requests (`agent_02`), Customer Complaints (`agent_03`), CV & Role (`agent_04`), New Employee (`agent_05`), Meeting (`agent_06`). Two are truthful placeholders (`agent_02`, `agent_05`); four have executable implementations (`agent_01`, `agent_03`, `agent_04`, `agent_06`), of which Meeting requires Kilo Gateway credentials to do real work.

---

## 2. Current Project Status

Verified after audit and fixes. "Ready" in the catalog means an implementation exists and is dispatchable; it does **not** mean every external dependency is configured.

| Component | Current Status | Verified Capabilities | Missing / Limitations |
|---|---|---|---|
| Email Agent (agent_01) | Implemented and verified | Import, deterministic/LLM analysis, CRITICAL–LOW priority, deadlines, ranking, stats, 10 orchestrator actions | No email provider connected (import only); LLM path not verified (no credentials) |
| Vacation Requests Agent (agent_02) | Scaffold / placeholder only | Correct registration; truthful `pending_configuration` result | No business logic, schemas, or tools |
| Customer Complaints Agent (agent_03) | Implemented and verified | Deterministic classification, priority, routing, lifecycle transitions, human-gated escalation, duplicate hints, bilingual rules | In-memory store (not durable); permissions declared on tools but not enforced by orchestrator; no LLM |
| CV & Role Agent (agent_04) | Implemented and verified | 1–10 CV screening, text/PDF/DOCX/TXT extraction, explainable scoring, ranking, batch resilience | LLM structured extraction not verified (no credentials); no persistence of results |
| New Employee Agent (agent_05) | Scaffold / placeholder only | Correct registration; truthful `pending_configuration` result | No business logic; the separate `agents/new_employee/` tree is a standalone prototype, not wired into the platform |
| Meeting Agent (agent_06) | Partially implemented / blocked by configuration | Real Kilo-backed transcript analysis, persistence, employee task creation, status transitions, reminders, statistics (all verified with fakes) | Cannot analyse without Kilo Gateway credentials; SMTP not configured so no real email sent; marked `ready` in catalog despite config dependency |
| Agent Catalog | Implemented and verified | Six stable slots, single source of truth | `agent_type` is `None` (owner framework pending) |
| Agent Registry | Implemented and verified | Resolves all six IDs exactly once | Registry metadata is a copy of catalog at init; no live sync if catalog mutated at runtime |
| Orchestrator | Implemented and verified | LangGraph compiled; all six dispatchable; status/history; action-task lifecycle | `check_permissions` node is a no-op; in-memory task store |
| Backend API | Implemented and verified | Agents, tasks, health, orchestrator, email-specific, task-management endpoints | No authentication/authorization |
| Database | Partially implemented | Email + Meeting SQLAlchemy tables with SQLite fallback verified | PostgreSQL/pgvector never reached in this environment; Redis not configured |
| Frontend | Implemented and verified | Dashboard, six agent routes, orchestrator, task pages; production build succeeds | No frontend test runner configured |

Final test result: **251 passed, 1 skipped** (`pytest -q`). Frontend build: success. See §14.

---

## 3. Repository Structure

Real paths under `D:\Agent\` (discovered, not assumed):

| Path | Responsibility | Developers modify when… |
|---|---|---|
| `agents/<directory>/` | Owner-provided specifications and restrictions (`AGENT_INFORMATION_AND_RESTRICTIONS.md`, `README.md`). `new_employee/` also contains a **standalone prototype** (`main.py`, `agent/`, `rag/`, `tools/`, `backend/app.py`, `tests/`). | Reading requirements; **not** the executable backend. Prototype is not imported by the platform. |
| `backend/app/agents/catalog.py` | Authoritative ID ↔ name ↔ directory ↔ route ↔ status mapping. | Adding/renaming an agent slot (never change existing IDs). |
| `backend/app/agents/base/base_agent.py` | Shared `BaseAgent`, auto-registration, `AgentState` contract lives in `orchestration/state.py`. | Changing the agent contract for everyone. |
| `backend/app/agents/agent_01/…06/` | Executable agent code (`agent.py`, `schemas.py`, `tools.py`; agent_01 also `service.py`, `llm.py`, `analyzer.py`, `priority.py`, etc.). | Implementing one agent's behaviour. |
| `backend/app/orchestration/` | `orchestrator.py`, `graph_builder.py`, `router.py`, `state.py`, `agent_registry.py`. | Changing shared execution flow. |
| `backend/app/api/routes/`, `backend/app/api/schemas/` | Flask blueprints and Pydantic request/response models. | Changing public API. |
| `backend/app/integrations/kilo_gateway/` | Exclusive LLM client. | Changing gateway behaviour. |
| `backend/app/repositories/`, `backend/app/models/` | SQLAlchemy persistence for Email and Meeting. | Changing storage. |
| `backend/app/config/settings.py`, `backend/.env.example` | Central env-driven settings. `backend/.env` exists locally and is gitignored. | Adding configuration. |
| `backend/app/core/` | Exceptions, logging, secret-key check. | Cross-cutting concerns. |
| `backend/app/services/`, `backend/app/utils/`, `backend/app/memory/`, `backend/app/rag/` | Reminder scheduler (declared), deadline utils; `memory`/`rag` are empty placeholders. | Shared utilities. |
| `backend/tests/unit/`, `integration/`, `orchestration/` | Pytest suites. | Adding coverage. |
| `frontend/src/js/`, `frontend/src/agents/`, `frontend/src/css/` | SPA boot/router, components, views, dedicated complaint/CV pages. | Frontend behaviour. |
| `frontend/dist/` | Vite production output (gitignored). | Never edit manually. |
| `docs/` | Additional design/status docs (may lag behind code). | Reference only; `Documentation.md` is authoritative for current state. |
| `scripts/` | `check_environment.py`, `setup.py`, `run_development.py`. | Environment tooling. |
| `docker-compose.yml`, `nginx.conf`, `backend/Dockerfile` | Deployment scaffold; not run in this audit. | Deployment work. |
| `README.md`, `RUN_AND_ENV.md`, `RUN_AND_ENV.txt`, `PROJECT_IDEAS_AND_SCENARIOS.md` | Project overview/run instructions (some counts are stale). | Reference only. |

---

## 4. System Architecture and Execution Flow

Actual sequence for `POST /api/tasks`:

1. **User submits a task** in the SPA (or via HTTP client).
2. **Frontend** calls `api.submitTask` (`frontend/src/js/api/api.js`) → `POST /api` + `/tasks` with `{agent_id, input, metadata}`.
3. **Flask** `tasks_bp.submit_task` parses JSON into `TaskSubmitRequest` (Pydantic). Invalid body → `400 validation_error`.
4. **Orchestrator** `submit_task` verifies `agent_id` is non-empty and registered (`AgentRegistry`), creates a `task_<hex>` record, redacts sensitive input keys per agent, stores it in the in-memory `_task_store`, and builds `AgentState`.
5. **LangGraph** invokes the compiled graph: `intake → validate → check_permissions → prepare_state → dispatch`.
6. `route_to_agent` selects node `agent_<id>`; the node calls `BaseAgent.get_registered(agent_id)`, instantiates the class, and calls `execute(state["input"])`.
7. The agent uses its own schemas/tools and shared services (repositories, Kilo Gateway, SMTP, deadline utils). Placeholder agents return `pending_configuration`.
8. The result router sends the state to `collect_result → update_status → END`, or to `error_handler`/`placeholder_agent`.
9. **Orchestrator** copies `status/output/error/history` back into the task record, performs Meeting-specific action-task creation when applicable, and returns a normalised response.
10. **API** wraps it as `{"success": true, task_id, agent_id, status, output, error, action_tasks}` with HTTP `202`; frontend renders it and can poll `GET /api/tasks/{id}`.

```mermaid
sequenceDiagram
    participant U as User/SPA
    participant API as Flask API
    participant O as CentralOrchestrator
    participant G as LangGraph
    participant R as AgentRegistry
    participant A as BaseAgent subclass
    participant S as Shared services/DB
    U->>API: POST /api/tasks {agent_id,input}
    API->>O: submit_task(...)
    O->>R: is_registered(agent_id)
    O->>O: create task record (in-memory)
    O->>G: invoke(AgentState)
    G->>G: intake, validate, check_permissions, prepare, dispatch
    G->>R: resolve via BaseAgent.get_registered
    G->>A: execute(input)
    A->>S: repository / Kilo / SMTP (as needed)
    S-->>A: data or truthful failure
    A-->>G: structured output dict
    G->>G: collect_result, update_status / error_handler
    G-->>O: final AgentState
    O->>O: persist status/output/history; meeting action tasks
    O-->>API: task response
    API-->>U: 202 JSON
```

**Error/status propagation**: `validate` failures set `status="failed"`; an agent result with `error: True` or `result="error"` sets `failed`; `result` in `{pending_configuration, not_configured}` sets `pending_configuration` and routes to the placeholder node; otherwise `completed`. Errors are returned in the task record's `error` field and in the API envelope — the API never fabricates success.

---

## 5. Detailed Documentation for Each Agent

### 5.1 Agent 01 — Email

**Identity**
- Canonical ID: `agent_01`; directory: `email`; implementation: `backend/app/agents/agent_01/`.
- Entry point: `agent.py::EmailAgent` (alias `Agent01`). Schemas: `schemas.py`. Tools: `tools.py` (declarative). Workflow: `service.py`; LLM: `llm.py`; deterministic engine: `analyzer.py`, `priority.py`, `deadlines.py`, `text.py`; samples: `samples.py`.
- Tests: `backend/tests/unit/test_email_*.py`, `backend/tests/integration/test_email_agent_api.py`.
- Config: `EMAIL_AGENT_DATABASE_URL`, `EMAIL_AGENT_ALLOW_SQLITE_FALLBACK`, `EMAIL_AGENT_SQLITE_PATH`, `EMAIL_AGENT_LLM_ENABLED`.

**Purpose**
Summarise incoming email and rank it by CRITICAL/HIGH/MEDIUM/LOW with explanation and confidence, extracting deadlines and required actions.

**Current Implementation**
Fully implemented for import/analysis/storage/ranking. Analysis uses Kilo Gateway structured JSON when configured; otherwise a deterministic heuristic engine is used and the stored record is labelled `engine=heuristic`, `llm_status=not_configured|disabled|timeout|error|…`. No fabricated LLM results.

**What This Agent Can Currently Do**
- `status` / `stats`: database and LLM readiness / totals and priority counts.
- `import_emails`: store one or many emails, deduplicated by message-id or content fingerprint.
- `process_email` / `reprocess_email` / `process_pending`: analyse and persist; idempotent unless forced.
- `list_ranked` / `get_email`: ranked reads (priority → nearest deadline → recency).
- `analyze_email`: analyse without persisting.
- `load_samples`: import and process a realistic sample set.
- Orchestrator actions via `POST /api/tasks` with `{"agent_id":"agent_01","input":{"action":...}}`.

**Internal Execution Flow**
`EmailAgent.execute` → resolves action → `_dispatch` → `EmailAgentService` → `EmailInput` (Pydantic) → `llm.analyze_with_llm` (Kilo) or `analyzer.analyze_email` → `EmailAnalysis.to_record_fields()` → `EmailRepository.save_analysis` → `recompute_ranks`.

**Input / Output Contracts**
- Input: `{"action": <one of 10 actions>, "email": {...}, "emails": [...], "email_id": str, "priority": CRITICAL|HIGH|MEDIUM|LOW, "limit": int, "force": bool, "process": bool}`. `EmailInput` requires a non-empty `sender` and at least a subject or body.
- Output: `{"agent_id":"agent_01","result":"success"|"error","action":str,"implemented":true,"data":{...}}`; errors add `error:true`, `error_code`, `message`.

**Tools and Services**
Declarative `TOOLS`: `email.import`, `email.summarize`, `email.classify_priority`, `email.rank`, `email.stats` with declared permissions (`email:store`, `email:analyze`, `email:read`). Services: `EmailRepository` (SQLAlchemy), `KiloGatewayClient`. Permissions are metadata only — the orchestrator does not enforce them.

**How to Run**
Inside the backend. Start Flask from `backend/` with the venv, then call `/api/tasks` or the dedicated `/api/agents/email/*` endpoints. Unit tests: `python -m pytest tests/unit/test_email_agent_execute.py tests/unit/test_email_llm_fallback.py tests/unit/test_email_repository.py -q`.

**Current Limitations**
No mailbox/IMAP integration (nothing is sent or deleted); LLM path untested without credentials; no per-user scoping; `check_permissions` is a no-op.

**What Is Still Needed**
1. Critical: none for core deterministic behaviour. 2. Functional: real mailbox connector; LLM verification. 3. Integration: permission enforcement. 4. Testing: LLM golden-path with configured gateway. 5. Security: tenant/owner scoping of stored emails.

**Recommended Next Steps**
Wire a read-only mail source → verify Kilo path with credentials → enforce declared permissions → add multi-tenant keys → extend API docs.

---

### 5.2 Agent 02 — Vacation Requests

**Identity**
ID `agent_02`; directory `vacation_requests`; implementation `agent.py::Agent02`; schemas/tools are placeholders; tests: none dedicated (covered by collective integration test).

**Purpose**
Owner-specified vacation request agent; specification not yet supplied.

**Current Implementation**
Placeholder only. `execute()` validates the input is a dict and returns `{agent_id, result: "pending_configuration", implemented: false, message, input_received}`. Correctly registered; never fabricates success.

**What It Can Do**
Only report `pending_configuration` through the orchestrator/API.

**Internal Flow**
`Agent02.execute → validate_input → pending_configuration`.

**Contracts**
Input: any JSON object. Output: as above. No meaningful schema yet.

**Tools/Services**
`TOOLS = []`; no services used.

**How to Run**
`POST /api/tasks {"agent_id":"agent_02","input":{}}` → HTTP 202 with `status="pending_configuration"`.

**Limitations**
No business logic, no schemas, no tools, no persistence, no permissions.

**What Is Still Needed**
1. Critical: owner specification. 2. Functional: balance ledger, policy rules, approval flow. 3. Integration: HRIS connector, shared schemas. 4. Testing: unit + orchestrator + API. 5. Security: authorization for HR data.

**Next Steps**
Obtain spec → implement `schemas.py`/`tools.py` → set `implementation_status="ready"` in class and catalog → add tests → verify via orchestrator.

---

### 5.3 Agent 03 — Customer Complaints

**Identity**
ID `agent_03`; directory `customer_complaints`; implementation `agent.py::Agent03`; schemas `schemas.py` (`Agent03Input`, `Agent03Output`, `ComplaintsConfig`); deterministic tools `tools.py`; tests `tests/unit/test_agent_03_{agent,schemas,tools}.py`, `tests/integration/test_agent_03_api.py`.

**Purpose**
Deterministic complaint classification, priority, department routing, status lifecycle, and human-gated escalation recommendations, with English/Arabic keyword rules and privacy protections.

**Current Implementation**
Fully implemented and deterministic (no LLM). Three actions: `submit`, `transition_status`, `record_approval`. Configurable categories/priority rules. In-memory bounded store with hashed contact fingerprints; PII never logged or echoed.

**What It Can Do**
- Classify into configured categories and route to departments with reasons.
- Assign `low|medium|high|urgent`, recommend escalation, flag abusive language and prompt-injection attempts.
- Detect possible duplicates by contact hash + token similarity.
- Enforce allowed status transitions and block `pending_approval` until a **human** reviewer calls `record_approval` (self-approval by agent/system IDs rejected).
- Return explainable `Agent03Output` with `analysis_source="deterministic_rules"`.

**Internal Flow**
`Agent03.execute` → Pydantic `Agent03Input` validation → `submit_complaint` / `transition_complaint_status` / `record_escalation_approval` → normalize/neutralize → classify/priority → `_save_new_record` (bounded, thread-safe) → `_record_to_output`.

**Contracts**
Input example: `{"action":"submit","message":"My invoice is wrong","subject":"billing","channel":"web"}`. `submit` requires non-empty `message`; `transition_status` requires `complaint_id` + `target_status`; `record_approval` requires `complaint_id`, human `approved_by`, `decision`. Output: `Agent03Output` fields (`action`, `complaint_id`, `category`, `priority`, `department`, `status`, `escalation_required`, `approval_record`, `status_history`, `message`, `implemented`) — note: **no `result` key on success**; errors come from `report_error` with `error:true`.

**Tools/Services**
`classify_and_route_complaint`, `detect_priority_and_escalation`, `find_duplicate_hint`, `transition_complaint_status`, `record_escalation_approval`, each with declared `permission_requirements`. No external service; `SECRET_KEY` (or random per-process fallback) salts contact hashes.

**How to Run**
`POST /api/tasks {"agent_id":"agent_03","input":{...}}`. Tests: `python -m pytest tests/unit/test_agent_03_agent.py tests/unit/test_agent_03_schemas.py tests/unit/test_agent_03_tools.py tests/integration/test_agent_03_api.py -q`.

**Limitations**
In-memory store is not durable and not shared across Gunicorn workers; tool permissions are declared but not enforced by orchestrator; `approved_by` is not authenticated (no platform auth); no LLM/attachments processing (metadata only).

**What Is Still Needed**
1. Critical: durable repository; auth for reviewer identity. 2. Functional: LLM-assisted classification (optional). 3. Integration: permission enforcement. 4. Testing: multi-worker persistence. 5. Security: PII-safe note validation.

**Next Steps**
Move store to repository → enforce permissions → add auth-bound approver IDs → add service-level integration tests.

---

### 5.4 Agent 04 — CV & Role

**Identity**
ID `agent_04`; directory `cv_role`; implementation `agent.py::Agent04`; schemas `schemas.py`; extraction/scoring `tools.py`; tests `tests/unit/test_agent_04_{agent,schemas,tools}.py`, `tests/integration/test_agent_04_api.py`.

**Purpose**
Screen 1–10 CVs against a company job description and optional scoring config; return explainable, fair, advisory scores and rankings.

**Current Implementation**
Implemented deterministically with optional Kilo Gateway structured extraction fields present in schemas. Per-CV validation is resilient (bad CVs go to `failed_candidates`). PDF/DOCX/TXT extraction via `pypdf`/`python-docx`. Fairness policy encoded: identity fields never scored.

**What It Can Do**
- Accept `cv_text` or base64 `cv_file_base64` + `cv_filename` (`.pdf/.docx/.txt`), max 5 MB/CV and 20 MB/request.
- Score four configurable criteria (required skills 55, experience 25, nice-to-have 10, role relevance 10 by default; weights must sum to 100).
- Detect language, extract skills/experience, produce `ScoreBreakdown`, advisory `recommendation`, and `ranked_candidates` ordered by score.
- Return `human_review_notice`: no auto-rejection.

**Internal Flow**
`Agent04.execute` → `Agent04Input.model_validate` → `partition_cvs()` → per-CV `evaluate_single_cv` → sort → `Agent04Output.model_dump(mode="json")`.

**Contracts**
Input example: `{"job_description":{"title":"Dev","description":"Build APIs","required_skills":["Python"]},"cvs":[{"cv_text":"Python dev 5 years","candidate_label":"Jane"}]}`. Output: `{agent_id, result:"completed", mode, job_title, evaluated_count, failed_count, scoring_config_used, evaluation, ranked_candidates, failed_candidates, human_review_notice}`. Validation errors use `report_error`.

**Tools/Services**
`tools.py` declares extraction/scoring tools; uses `KiloGatewayClient` only when configured (LLM fields otherwise report `not_configured`/`fallback`). No DB persistence.

**How to Run**
`POST /api/tasks {"agent_id":"agent_04","input":{...}}`. Tests: `python -m pytest tests/unit/test_agent_04_agent.py tests/unit/test_agent_04_schemas.py tests/unit/test_agent_04_tools.py tests/integration/test_agent_04_api.py -q`. Requires `pypdf`, `python-docx` (now declared in both `requirements.txt` and `pyproject.toml`).

**Limitations**
LLM structured extraction not verified (no credentials); no result persistence; no authentication for candidate data; scoring is keyword-based (not semantic without Kilo).

**What Is Still Needed**
1. Critical: none for deterministic path. 2. Functional: verified LLM extraction path. 3. Integration: ATS/repository persistence. 4. Testing: LLM path, large-file edge cases. 5. Security: access control to candidate PII.

**Next Steps**
Verify Kilo path with credentials → add persistence → enforce permissions → add audit logging of decisions.

---

### 5.5 Agent 05 — New Employee

**Identity**
ID `agent_05`; directory `new_employee`; platform implementation `backend/app/agents/agent_05/agent.py::Agent05`. A **separate standalone prototype** lives at `agents/new_employee/` (own `main.py`, `agent/`, `rag/`, `tools/`, `backend/app.py`, `tests/`) and is **not imported by the platform**.

**Purpose**
Owner-specified onboarding agent; specification not yet supplied.

**Current Implementation**
Placeholder only, identical shape to agent_02: `execute()` returns truthful `pending_configuration`.

**What It Can Do**
Only report `pending_configuration` via the platform. The standalone prototype has its own code and tests, but it is not reachable through `/api/tasks` or the orchestrator.

**Internal Flow**
`Agent05.execute → validate dict → pending_configuration`.

**Contracts**
Input: any JSON object. Output: `{agent_id:"agent_05", result:"pending_configuration", implemented:false, message, input_received}`.

**Tools/Services**
Platform: none. Prototype: its own tool registry and RAG over local documents — out of scope of the shared platform.

**How to Run**
`POST /api/tasks {"agent_id":"agent_05","input":{}}` → `pending_configuration`. The prototype has its own unverified run scripts (`run.bat`, `run_web.bat`).

**Limitations**
No platform business logic; duplicate codebase (prototype vs platform) creates drift risk.

**What Is Still Needed**
1. Critical: owner spec and decision to port prototype. 2. Functional: onboarding workflows. 3. Integration: wire into shared services, not a second registry. 4. Testing: platform-level tests. 5. Security: HR data authorization.

**Next Steps**
Decide whether to port prototype logic into `agent_05/agent.py` using the shared BaseAgent; do not create a parallel architecture.

---

### 5.6 Agent 06 — Meeting

**Identity**
ID `agent_06`; directory `meeting`; implementation `agent.py::Agent06`; schemas `schemas.py`; SMTP tools `tools.py`; persistence `backend/app/repositories/meeting_repository.py`; tests `tests/unit/test_agent_06.py`, `tests/unit/test_meeting_*.py`, `tests/integration/test_meeting_api.py`, `tests/integration/test_all_agents_integration.py`.

**Purpose**
Analyse meeting transcripts through Kilo Gateway, extract decisions/action items, persist the analysis, then create employee tasks with notifications, reminders, status tracking and admin statistics (the orchestrator orchestrates the employee-task lifecycle).

**Current Implementation**
Real implementation, **blocked by configuration**: without Kilo credentials `execute()` returns `result="not_configured", implemented=false` (the orchestrator then reports `pending_configuration`). With a configured/faked gateway it parses and validates strict JSON, saves the meeting, and the orchestrator creates persisted employee tasks. The catalog marks it `ready` because an implementation exists.

**What It Can Do**
- Validate non-empty `transcript` (+ optional `employee_emails`).
- Ask Kilo for JSON `{summary, decisions[{description,evidence}], action_items[{title,employee_name,deadline,confidence,evidence}]}` with a strict system prompt (no invented tasks/names).
- Validate with `MeetingAnalysisOutput`, persist via `save_meeting`.
- Through orchestrator: resolve relative deadlines using `meeting_date`, dedupe by action-item id, map employee names to emails, persist tasks, attempt SMTP notification, track status transitions (`Unread→Read→Accepted→In Progress→Completed`, `Rejected`), record comments, send at most one deadline reminder, expose statistics endpoints.

**Internal Flow**
`Agent06.execute → MeetingInput validation → get_kilo_client().is_configured() → chat(...) → JSON parse + MeetingAnalysisOutput → save_meeting`. Then `CentralOrchestrator.submit_task` sees `result=="success"` → `get_meeting(meeting_id)` → `_create_action_tasks` → repository + SMTP → `_task_store`.

**Contracts**
Input: `{"transcript": str, "employee_emails": {name: email}, "meeting_date": "YYYY-MM-DD"}`. Output (success): `{agent_id, result:"success", implemented:true, analysis, meeting_id, meeting_saved, meeting_save_error, provider:"kilo_gateway", model}`. Not-configured: `{result:"not_configured", implemented:false, message}`. Invalid: `report_error`.

**Tools/Services**
`send_task_email`, `send_task_reminder_email` (SMTP from env; truthful failure when unconfigured), `MeetingRepository`, `normalize_deadline`, APScheduler reminder scheduler (declared). Tool permissions: none declared/enforced.

**How to Run**
`POST /api/tasks {"agent_id":"agent_06","input":{"transcript":"...", "employee_emails":{...}, "meeting_date":"..."}}`. Without Kilo credentials expect `pending_configuration`. Tests: `python -m pytest tests/unit/test_agent_06.py tests/unit/test_meeting_repository.py tests/unit/test_meeting_reminders.py tests/integration/test_meeting_api.py -q`.

**Limitations**
Kilo credentials absent → no real analysis; SMTP absent → no real notifications; `meeting_date` is read by the orchestrator but **not declared in `MeetingInput`** (Pydantic ignores extras); catalog output schema claims `summary/decisions/action_items` while actual success output nests them under `analysis`; in-process task store.

**What Is Still Needed**
1. Critical: Kilo credentials for real analysis; SMTP for notifications. 2. Functional: declare `meeting_date` in schema. 3. Integration: align catalog output schema with actual output. 4. Testing: real gateway/SMTP smoke tests. 5. Security: auth for task status changes and employee PII.

**Next Steps**
Add `meeting_date` to `MeetingInput` → align catalog output schema → configure Kilo/SMTP → verify real end-to-end with controlled test data.

---

## 6. Shared Infrastructure Documentation

| Component | File | Main interface | Notes / Limits |
|---|---|---|---|
| BaseAgent | `backend/app/agents/base/base_agent.py` | `BaseAgent`, `PlaceholderAgent`, `_REGISTERED_AGENTS`, `get_registered`, `list_registered`, `execute`, `validate_input`, `metadata`, `report_error`, `status_report` | Auto-registers subclasses by `agent_id`. Do not create a second base class. |
| AgentState | `backend/app/orchestration/state.py` | `AgentState(TypedDict, total=False)` | All fields optional; progressive population. |
| Catalog | `backend/app/agents/catalog.py` | `AGENT_CATALOG`, `get_catalog`, `get_entry`, `get_entry_by_directory` | Single source of truth; IDs stable. |
| Registry | `backend/app/orchestration/agent_registry.py` | `AgentRegistry`, `get_agent_registry` | Six slots from catalog; resolves all IDs. |
| Loader | `backend/app/agents/__init__.py` | `load_agent_implementations(force=False)` | **Fixed**: only imports/reloads modules whose class is not registered; never reloads an already-registered module (avoids class-identity churn). `force=True` re-executes all. |
| Router | `backend/app/orchestration/router.py` | `route_to_agent`, `validate_agent_availability` | Conditional edge targets are node names. |
| Graph builder | `backend/app/orchestration/graph_builder.py` | `build_graph`, node functions, `_FallbackGraph` | Real LangGraph compile; fallback only if LangGraph missing. `check_permissions` is a no-op. |
| Orchestrator | `backend/app/orchestration/orchestrator.py` | `CentralOrchestrator.submit_task/get_task/list_tasks/update_task_status/send_due_task_reminders/get_employee_task_statistics/status/health_check`, `get_orchestrator` | In-memory `_task_store`; per-agent sensitive-key redaction; Meeting action-task lifecycle. Not safe across multiple worker processes. |
| Kilo Gateway | `backend/app/integrations/kilo_gateway/__init__.py` | `KiloGatewayClient.chat/status`, `get_kilo_client`, `reset_kilo_client` | Exclusive LLM layer; truthful statuses: `not_configured`, `timeout`, `rate_limited`, `unavailable`, `error`, `success`. |
| Email repository | `backend/app/repositories/email_repository.py` | `EmailRepository`, `get_email_repository` | SQLAlchemy; PostgreSQL with SQLite fallback; masked URLs in logs. |
| Meeting repository | `backend/app/repositories/meeting_repository.py` | `MeetingRepository`, `get_meeting_repository`, module wrappers | Same fallback strategy. |
| Settings | `backend/app/config/settings.py` | `get_settings` (lru_cache) | Central `load_dotenv()`; `reset` via `cache_clear()` in tests. |
| Core | `backend/app/core/` | exceptions, logging, `require_secret_key` | Production refuses default secret. |

**How to test shared infrastructure**: `python -m pytest tests/orchestration -q` and `python -m pytest tests/unit/test_base_agent.py tests/unit/test_platform_config_security.py -q`.

**Do not change without platform coordination**: `catalog.py`, `base_agent.py`, `state.py`, `agent_registry.py`, `orchestrator.py`, `graph_builder.py`, `settings.py`.

---

## 7. API Documentation

Base URL `http://localhost:5000`. All responses use `{"success": bool, ...}`. Implemented endpoints (discovered in source):

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Platform info + endpoint map |
| GET | `/api/health` | Health, agent counts, Kilo/DB/Redis status |
| GET | `/api/orchestrator/status` | Graph/registry status |
| GET | `/api/agents` | List six catalog agents |
| GET | `/api/agents/{agent_id}` | One agent (404 if unknown) |
| POST | `/api/tasks` | Submit task (202) |
| GET | `/api/tasks/{id}` | Retrieve parent or employee task (404 if unknown) |
| GET | `/api/tasks` | Task history |
| GET | `/api/tasks/employee` | Employee action tasks |
| GET | `/api/tasks/statistics` | Employee task statistics |
| PATCH | `/api/tasks/{id}/status` | Update employee task status (`Read|Accepted|Rejected|In Progress|Completed`) |
| POST | `/api/tasks/reminders/run` | Run due-task reminder check |
| GET/POST/… | `/api/agents/email/...` | Email Agent dedicated endpoints (`status`, `stats`, `emails`, `emails/{id}`, `/summary`, `/priority`, `/process`, `/process`, `/ranked`, `/analyze`, `/samples`) |

**Submit task** — request:
```json
{"agent_id": "agent_03", "input": {"action": "submit", "message": "My invoice is wrong", "subject": "billing"}, "metadata": {}}
```
Successful response (HTTP 202):
```json
{"success": true, "task_id": "task_ab12cd34ef56", "agent_id": "agent_03", "status": "completed", "output": {"agent_id": "agent_03", "action": "submit", "complaint_id": "cmp_...", "category": "billing_and_payment", "priority": "medium", "status": "assigned", "implemented": true}, "error": null, "action_tasks": []}
```
Error responses: `400 validation_error` (bad body), `404 agent_not_found` (unknown ID), `500 task_submission_failed`. An agent-reported failure returns HTTP 202 with `status="failed"` and a non-null `error`.

**Addressing each agent**: use the canonical IDs `agent_01`…`agent_06` in `agent_id`. Directory names (`email`, `cv_role`, …) are **not** valid task IDs; they are only frontend routes and documentation names.

**Status values**: parent tasks — `submitted`, `completed`, `failed`, `pending_configuration`; employee action tasks — `Unread`, `Read`, `Accepted`, `Rejected`, `In Progress`, `Completed`.

---

## 8. Environment Setup and Configuration

- Python **3.11.9** was used in the verified venv (`backend/.venv`); `requires-python = ">=3.11"`.
- Node **v24.14.0**, npm **11.9.0**; Vite 5.4.x.
- Backend deps: `backend/requirements.txt` (also mirrored in `backend/pyproject.toml`, now including `pypdf==7.2.0` and `python-docx==1.2.0`).
- `backend/.env` exists locally and is gitignored; `backend/.env.example` documents all variables with **placeholder** values only. Never commit real credentials.

Required/optional variables (see `.env.example`):
- Flask: `FLASK_ENV`, `FLASK_DEBUG`, `SECRET_KEY`, `BACKEND_HOST`, `BACKEND_PORT`, `API_BASE_URL`, `FRONTEND_URL`.
- Database: `DATABASE_URL` (default PostgreSQL URL; SQLite fallback used when unreachable).
- Email Agent: `EMAIL_AGENT_DATABASE_URL`, `EMAIL_AGENT_ALLOW_SQLITE_FALLBACK`, `EMAIL_AGENT_SQLITE_PATH`, `EMAIL_AGENT_LLM_ENABLED`.
- Meeting Agent: `MEETING_AGENT_DATABASE_URL`, `MEETING_AGENT_ALLOW_SQLITE_FALLBACK`, `MEETING_AGENT_SQLITE_PATH`, `MEETING_REMINDER_INTERVAL_HOURS`.
- SMTP: `SMTP_HOST`, `SMTP_PORT`, `SMTP_EMAIL`, `SMTP_PASSWORD` (blank ⇒ notifications disabled).
- Kilo Gateway: `KILO_GATEWAY_BASE_URL`, `KILO_GATEWAY_API_KEY`, `KILO_GATEWAY_MODEL`, `KILO_GATEWAY_TIMEOUT_SECONDS` (blank ⇒ `not_configured`).
- Redis: `REDIS_URL`, `REDIS_ENABLED` (declared; not used by the tested paths).

In this audit: Kilo = **not configured**; PostgreSQL = **unreachable** (SQLite fallback used); Redis = **not configured**; SMTP = **not configured**. No credentials were exposed or printed.

---

## 9. How to Run the Full Platform

From PowerShell:

```powershell
# Backend
cd D:\Agent\backend
.\.venv\Scripts\python.exe -m flask --app app run --debug
# health: http://localhost:5000/api/health

# Frontend (second terminal)
cd D:\Agent\frontend
npm run dev
# SPA: http://localhost:5173/#/
```

Submit a task:
```powershell
Invoke-RestMethod -Method Post -ContentType "application/json" `
  -Body '{"agent_id":"agent_01","input":{"action":"stats"}}' `
  -Uri "http://localhost:5000/api/tasks"
```
Retrieve it with `GET http://localhost:5000/api/tasks/<task_id>`.

Docker Compose/Nginx/Gunicorn files exist but were **not run** in this audit. Running from `backend/` (or with `PYTHONPATH=backend`) is required for imports.

---

## 10. Testing Guide

```powershell
cd D:\Agent\backend
.\.venv\Scripts\python.exe -m pytest -q                # 251 passed, 1 skipped (verified)
.\.venv\Scripts\python.exe -m pytest tests/unit -q     # unit suites
.\.venv\Scripts\python.exe -m pytest tests/orchestration -q  # catalog, routing, loader
.\.venv\Scripts\python.exe -m pytest tests/integration -q    # API + collective integration

cd D:\Agent\frontend
npm run build                                          # success (verified)
```

Per-agent examples:
```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit/test_email_agent_execute.py -q
.\.venv\Scripts\python.exe -m pytest tests/unit/test_agent_03_agent.py tests/unit/test_agent_03_tools.py -q
.\.venv\Scripts\python.exe -m pytest tests/unit/test_agent_04_agent.py tests/unit/test_agent_04_tools.py -q
.\.venv\Scripts\python.exe -m pytest tests/unit/test_agent_06.py -q
```

The single skipped test is `test_platform_config_security.py::test_settings_module_loads_dotenv_centrally`; it refuses to overwrite the existing real `backend/.env`. Known gaps: no frontend test runner; LLM/Kilo and SMTP real-service tests are absent; multi-worker persistence is untested.

---

## 11. Integration and Development Guide

To add a capability to an existing agent:
1. Read `agents/<directory>/AGENT_INFORMATION_AND_RESTRICTIONS.md` and `README.md`.
2. Inspect `backend/app/agents/agent_0N/` and keep the canonical `agent_id`.
3. Update that agent's `schemas.py` (Pydantic) — never weaken validation to pass tests.
4. Implement business logic in `agent.py`/`tools.py`/`service.py` as appropriate.
5. Declare tools and permission requirements; remember the orchestrator's permission node is currently a no-op.
6. Add unit tests (success, failure, invalid input, schema contract).
7. Verify `execute()` through `POST /api/tasks` with the real orchestrator.
8. Add/refresh integration test in `tests/integration/`.
9. Update this document and `docs/IMPLEMENTATION_STATUS.md`.
10. Open a PR; do not commit directly to `main` as a matter of project practice.

**Agent-specific changes**: files under `backend/app/agents/agent_0N/` and that agent's tests. **Shared platform changes**: `catalog.py`, `base_agent.py`, `state.py`, `agent_registry.py`, `orchestrator.py`, `graph_builder.py`, `settings.py`, API routes — require coordination and full regression. **Never** create a second registry, orchestrator, BaseAgent, AgentState, or parallel agent architecture.

---

## 12. Known Issues and Missing Features

| Severity | Affected | Description | Root cause / Blocked by |
|---|---|---|---|
| High | Platform (all agents) | Permission checks are not enforced; `check_permissions` is a no-op and tool `permission_requirements` are metadata only. | Planned auth layer not implemented. |
| High | Platform | No authentication/authorization on any endpoint; employee task status changes are unauthenticated. | Out of scope of foundation. |
| High | agent_06 | Marked `ready` but cannot perform real analysis without Kilo credentials. | Missing configuration. |
| Medium | Platform | In-memory `_task_store` is per-process; not safe with multiple Gunicorn workers. | No durable platform task repository. |
| Medium | Agent 06 | `meeting_date` used by orchestrator but absent from `MeetingInput` schema; catalog output schema does not match actual output. | Schema drift. |
| Medium | Agents 03/04 | Output contracts inconsistent (`result` key missing on agent_03 success). | Independent agent evolution. |
| Medium | agent_02/05 | Placeholder agents have no business logic. | Owner specification pending. |
| Medium | agent_05 | Standalone prototype duplicates functionality outside platform. | Architectural decision pending. |
| Low | Frontend | No frontend test suite; only production build is verified. | Not configured. |
| Low | Deployment | Docker/Compose/Nginx/Gunicorn not run or verified. | Environment. |
| Missing config | Kilo, SMTP, PostgreSQL, Redis | Real external integrations unverified. | Credentials/services absent. |

---

## 13. Development Roadmap

1. **Critical**: obtain owner specifications for agent_02/05; decide prototype porting.
2. **Critical**: configure Kilo Gateway; verify real agent_06/agent_01/agent_04 LLM paths with controlled data.
3. **High**: implement authorization and enforce declared permissions in the orchestrator.
4. **High**: durable platform task repository (replace in-memory store) for multi-worker safety.
5. **Medium**: fix schema drift (agent_06 `meeting_date`, catalog output schemas; align `result` keys).
6. **Medium**: repository-backed complaint store; port New Employee prototype into the shared contract.
7. **Medium**: configure SMTP and verify notification/reminder flows with test doubles then real sandbox.
8. **Low**: add frontend tests; verify Docker deployment; add Ruff/MyPy config if desired (not installed now).

---

## 14. Audit and Verification Evidence

- **Agents individually audited**: all six — source, schemas, tools, catalog entry, registration, BaseAgent inheritance, and tests inspected.
- **Agents tested through the real orchestrator**: all six via `tests/integration/test_all_agents_integration.py` and direct API probes: `agent_01`, `agent_03`, `agent_04` returned `completed`; `agent_02`, `agent_05` returned truthful `pending_configuration`; `agent_06` returned `pending_configuration` without credentials and `completed` with a faked Kilo response.
- **Integration tests**: catalog/registry consistency, loader repair, bad-input isolation, sequential state isolation, meeting end-to-end with persisted employee tasks, API list/detail/submit/retrieve, unknown-agent handling — all passed.
- **Concurrency probe**: 60 parallel tasks via `ThreadPoolExecutor` — 60 unique task IDs, no agent/status/ID mismatches in-process. Multi-worker behaviour remains a documented limitation.
- **Commands executed**: `python -m pytest -q` → **251 passed, 1 skipped**; `python -m compileall -q app` → clean; `npm run build` → success (23 modules transformed); API probes via Flask `test_client`.
- **Frontend build**: success; output in `frontend/dist/` (gitignored).
- **Remaining unverified integrations**: Kilo Gateway (real), SMTP (real), PostgreSQL/pgvector, Redis, Docker deployment.
- **Known blockers**: missing owner specifications; missing external credentials; no auth layer.
- **Fixes applied**: (1) agent loader class-identity bug (see report BUG-01); (2) declared-but-missing dependencies installed and `pyproject.toml` synchronised with `requirements.txt`.
- **Final verdict**: **VERIFIED WITH LIMITATIONS**.

See `AGENT_AUDIT_AND_INTEGRATION_REPORT.md` for the detailed test log and issue register.
