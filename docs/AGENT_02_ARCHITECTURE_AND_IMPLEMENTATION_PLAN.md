# Agent 02 — Autonomous AI Leave Management Agent: Architecture and Implementation Plan

> **Document type:** Architecture and implementation planning. **No application code has been changed by this document.**
> **Source of truth:** the repository at `D:\Agent`, branch `main`, HEAD `f68ec28`, working tree clean at inspection time (2026-12-19).
> **Status legend used throughout:** `VERIFIED` (read/inspected or executed during this review) · `IMPLEMENTED (not executed here)` · `PARTIAL` · `PLACEHOLDER` · `PROPOSED / NEW` · `BLOCKED` · `UNRESOLVED`.

---

## 1. Executive Summary

This plan designs **Agent 02 — Autonomous AI Leave Management Agent** as a specialist *inside* the existing Company Agents Platform. It deliberately reuses the single Flask app, single `CentralOrchestrator`, single LangGraph platform graph, single `AgentRegistry`, single `AgentState`, single `BaseAgent`, single catalog, single Kilo Gateway, and the existing Vanilla-JS/Vite frontend. No second application, orchestrator, registry, base class, or frontend framework is introduced.

**Evidence-based starting point.** Agent 02 is currently a truthful placeholder: `backend/app/agents/agent_02/agent.py` lines 16–50 defines `Agent02(BaseAgent)` with `implementation_status = "pending_configuration"`, empty schemas/tools, and `execute()` returning `pending_configuration`. The catalog slot is `backend/app/agents/catalog.py` lines 83–100. There is no leave domain code, no employee/leave tables, no authentication, no permission enforcement, and no migration tooling. Kilo Gateway is `not_configured`, PostgreSQL is unreachable locally with SQLite fallback in the two existing agents, Redis is declared but unused, and Gunicorn is configured with 4 workers (`docker-compose.yml` line 60) while the platform task store is in-process memory.

**What is proposed.** A bounded-autonomy leave system with: deterministic policy and work-calendar engines; an authoritative append-only leave ledger; a conflict-resolution engine that enumerates feasible allocations from hard constraints and lets the LLM select *and explain* only inside that feasible set; an independent deterministic validator; an authorization guard that is the sole gate for execution; transactional reservations with row locking and database-enforced idempotency; a transactional outbox for notifications; an independent cancellation lifecycle; appeals and human overrides that never erase history; and a progressive rollout (Simulation → Shadow → Limited Pilot → Controlled Production) with a kill switch that disables only *new autonomous execution*, never existing approvals or reservations.

**Critical prerequisite.** The platform has **no authentication and a no-op permission node** (`graph_builder.py` `_node_check_permissions`, lines 58–67; `core/security.py` only guards the Flask secret). Autonomous leave decisions therefore **must not execute writes** until real authorization exists. Phase 0 and Phase 5 make this explicit as a blocker, not a footnote.

**Ready for implementation planning review:** yes — the design is grounded in inspected interfaces and labels every unresolved company decision. **Ready for production:** no — not a single production-readiness item can currently be marked Verified; see §39.

---

## 2. Product Scope and Confirmed Decisions

### 2.1 Confirmed requirements (from the brief)

- Official name: **Agent 02 — Autonomous AI Leave Management Agent**; canonical ID remains `agent_02`.
- Natural-language employee interaction; understanding, clarification, authorized context retrieval, eligibility/policy validation, authoritative balance retrieval, team coverage evaluation, bounded conflict resolution, authorized execution, explanation, notification, and audit.
- **Conflict resolution is autonomous within configured limits** — not blanket escalation.
- **Scope is leave management only**: no recruitment, CV screening, payroll, attendance, performance, promotion, onboarding, or general HR case management in release 1.
- Four decision levels (autonomous approval, autonomous conflict resolution, conditional decision, human escalation) — formalised in §11.
- Hard separation of LLM reasoning from authoritative calculation, authorization, and execution — §9, §11.12.

### 2.2 Evidence in the repository that informs (but does not approve) this scope

- `PROJECT_IDEAS_AND_SCENARIOS.md` lines 363–392 ("Intelligent Leave and Absence Management") lists required data, a versioned policy registry, deterministic balance calculation, coverage checks, and explicit "auto-approval only if the company explicitly enables that policy".
- `PROJECT_IDEAS_AND_SCENARIOS.md` lines 662–696 (Scenario A) adds identity/authorization checks, independent verification of the saved record, and audit of decision + policy version.
- `agents/vacation_requests/AGENT_INFORMATION_AND_RESTRICTIONS.md` lines 6, 12 ("Prohibited: inventing entitlements"; "Permissions … currently no-op") and `backend/app/agents/agent_02/README.md` lines 23–27 set the implementation guardrails.
- `agents/new_employee/data/documents/doc-002-leave-policy.md` contains concrete leave numbers (21/30 days annual, 5 days carry-over, 15 sick days, 5 marriage, 3 bereavement, 90 maternity, one-week notice, manager approval) and `agents/new_employee/data/company_data.json` lines 2–7 describe "Afaq Digital Solutions" with a Sunday–Thursday work week. **These belong to the New Employee prototype's illustrative dataset, not to an approved Agent 02 company policy.** They are listed in §38 as candidate defaults requiring owner approval and must never be silently adopted.

---

## 3. Current Repository Architecture Audit

### 3.1 Existing component audit (all statuses from inspection)

| Component | Exact path | Inspected responsibility | Status | Integration points |
|---|---|---|---|---|
| Flask factory | `backend/app/__init__.py` (15–143) | Creates app, config, error handlers, blueprints; initialises orchestrator/registry and agent table schemas in app context | VERIFIED | Registers `health`, `agents`, `tasks`, `orchestrator`, `email_agent` BPs (33–43) |
| Settings | `backend/app/config/settings.py` (17–124) | Env-driven Pydantic settings, `get_settings()` lru_cache | VERIFIED | All modules |
| Core security | `backend/app/core/security.py` (8–13) | Only `require_secret_key()` production guard | VERIFIED — **not an auth system** | App factory line 27 |
| Exceptions | `backend/app/core/exceptions.py` (8–94) | `ValidationError`, `AgentNotFoundError`, `CompanyAgentError`, etc. | VERIFIED | API + orchestrator |
| Logging | `backend/app/core/logging.py` (11–26) | `basicConfig` + logger factory | VERIFIED | Platform-wide |
| AgentState | `backend/app/orchestration/state.py` (9–26) | `TypedDict(total=False)` with 11 shared fields | VERIFIED | Graph nodes |
| AgentRegistry | `backend/app/orchestration/agent_registry.py` (22–97) | Six catalog slots, `get_agent_registry()` singleton | VERIFIED | API + orchestrator + graph |
| Router | `backend/app/orchestration/router.py` (14–53) | `route_to_agent` → `agent_<id>` or `error_handler`; unused `validate_agent_availability` | VERIFIED | Graph conditional edge |
| Graph builder | `backend/app/orchestration/graph_builder.py` (146–215, 218–278) | Builds/compiles LangGraph; per-agent nodes; `_FallbackGraph` | VERIFIED | Orchestrator |
| Orchestrator | `backend/app/orchestration/orchestrator.py` (77–608) | Task lifecycle, in-memory `_task_store`, redaction, Meeting action tasks | VERIFIED | API routes |
| BaseAgent | `backend/app/agents/base/base_agent.py` (21–94) | Abstract `execute`, auto-registration, metadata/error/status helpers | VERIFIED | All agents |
| Agent loader | `backend/app/agents/__init__.py` (21–72) | Imports agent modules; **fixed** to avoid reloading registered classes | VERIFIED | App factory + orchestrator |
| Catalog | `backend/app/agents/catalog.py` (20–227) | Single source of truth for 6 slots | VERIFIED | Registry, API, frontend |
| Kilo Gateway | `backend/app/integrations/kilo_gateway/__init__.py` (44–272) | Exclusive `chat()`, truthful statuses | VERIFIED; **not configured in this environment** | Agents 01/04/06 |
| Email persistence | `backend/app/repositories/email_repository.py` (78–189) | SQLAlchemy, PostgreSQL→SQLite fallback, masked URLs | VERIFIED (SQLite path) | Agent 01 |
| Meeting persistence | `backend/app/repositories/meeting_repository.py` (101–172) | Same pattern, `employee_action_tasks` | VERIFIED (SQLite path) | Agent 06 + orchestrator |
| Models | `backend/app/models/email.py` (30–89), `backend/app/models/meeting.py` (31–132) | Each agent owns a private `DeclarativeBase` and prefixed tables | VERIFIED | Repositories |
| Task API | `backend/app/api/routes/tasks.py` (17–319) | Submit/get/list/update status/reminders | VERIFIED | Frontend |
| Agents API | `backend/app/api/routes/agents.py` (15–66) | Catalog-backed list/detail | VERIFIED | Frontend nav |
| Task schema | `backend/app/api/schemas/task.py` (9–24) | `TaskSubmitRequest(agent_id, input, metadata)` | VERIFIED | POST /api/tasks |
| Frontend boot/router | `frontend/src/js/app.js` (18–94) | Hash routes; `AGENT_PAGES` custom-page map (18–20) | VERIFIED | All pages |
| Frontend API client | `frontend/src/js/api/api.js` (31–69) | Fetch wrapper; email endpoints | VERIFIED | Components |
| Generic agent page | `frontend/src/js/views/agent-page.js` (10–148) | JSON-task workspace for non-custom agents | VERIFIED | agent_02 route today |
| Nav | `frontend/src/js/components/nav.js` (3–27) | Built from `/api/agents` catalog | VERIFIED | Catalog |
| Profiles | `frontend/src/js/profiles.js` (38–55) | `vacation_requests` copy is TBD | VERIFIED | Generic page |
| Deployment | `docker-compose.yml`, `nginx.conf`, `backend/Dockerfile` | Postgres+pgvector, Redis, Gunicorn ×4, Vite dev, Nginx | VERIFIED as files; **not executed** | Ops |
| Background jobs | `backend/app/services/reminder_scheduler.py` (34–47) | APScheduler standalone process; no Celery/Redis queue | VERIFIED | Agent 06 |
| Migration tooling | — | No Alembic/migrations directory found | **MISSING** | New requirement |
| Authentication | — | None | **MISSING** | Blocker |
| Tenant/company context | — | No tenant column or principal in state | **MISSING** | Blocker for isolation |

### 3.2 Documentation vs. source discrepancies (source wins)

- `docs/IMPLEMENTATION_STATUS.md` line 13 says "76 passed" and line 16 "E2E smoke agent_04 → pending_configuration"; the current source has four implemented agents and the verified suite is 251 passed / 1 skipped. Use `Documentation.md` and `AGENT_AUDIT_AND_INTEGRATION_REPORT.md` (committed in `7cb1604`) for current status.
- `docs/ARCHITECTURE.md` line 94 claims `require_secret_key()` "not called at startup"; `app/__init__.py` line 27 **does** call it.
- `docs/ENVIRONMENT_GUIDE.md` line 38 claims `nginx.conf` is missing; the file exists.
- `docs/API_CONTRACTS.md` shows `agents_ready: 0` and all agents pending; live `/api/health` reports `agents_ready: 4`.
- `PROJECT_IDEAS_AND_SCENARIOS.md` and the New Employee prototype contain leave rules that are **illustrative**, not owner-approved Agent 02 policy.

---

## 4. Existing Orchestrator and Agent Integration Analysis

### 4.1 Exact request-to-agent contract (VERIFIED)

1. `POST /api/tasks` → `tasks_bp.submit_task` (`tasks.py` 17–91) → `TaskSubmitRequest` (`agent_id:str`, `input:dict={}`, `metadata:dict|None`) → `CentralOrchestrator.submit_task`.
2. `submit_task` (`orchestrator.py` 127–222) checks `agent_id` non-empty and `registry.is_registered`; builds `task_<12hex>`; redacts per-agent sensitive keys (`SENSITIVE_INPUT_KEYS_BY_AGENT`, 32–37); stores in `_task_store` (26–27); constructs `AgentState` with `input`, `metadata`, `history`, empty output.
3. `self._graph.invoke(initial_state)`; graph nodes append history; `route_to_agent` returns `agent_agent_02`.
4. `_make_agent_node` (`graph_builder.py` 218–278) calls `BaseAgent.get_registered(agent_id)`, instantiates with **no arguments**, then `agent.execute(state["input"])`. It classifies results: `error: True` / `result == "error"` → `failed`; `result in {pending_configuration, not_configured}` → `pending_configuration` routed to placeholder; otherwise `completed`.
5. For `agent_06` only, success triggers `_create_action_tasks` (224–332) — proof that agent-specific orchestrator hooks already exist and are the approved place for cross-cutting workflows.
6. Result is copied into the task record; `GET /api/tasks/{id}` returns it.

### 4.2 Orchestrator contract analysis

| Aspect | Current behaviour | Consequence for Agent 02 |
|---|---|---|
| Registration | `BaseAgent.__init_subclass__` (36–41) registers by `agent_id`; `load_agent_implementations()` imports all 6 modules | Agent02 class must be importable and keep `agent_id="agent_02"`; no manual registry call |
| Instantiation | `agent_cls()` with **no args** | Agent02 `__init__` must have all-default arguments; no injected services via constructor at dispatch time |
| Input | Only `state["input"]` reaches `execute` | All business fields must be in `input`; actor/tenant must be injected by API, not trusted from client |
| Context | `state["metadata"]` exists but is **not passed** to the agent | Blocker: actor, tenant, conversation ID, request ID and auth claims cannot reach domain services (see §33.1) |
| State shape | `AgentState` TypedDict, all fields optional | Agent02 internal state should **inherit** `AgentState` and add domain fields (§22.3) |
| Permissions | `check_permissions` sets a flag only (58–67) | Must add real authorization before autonomous writes |
| Errors | `report_error()` returns `error:True`; orchestrator marks `failed` | Agent02 must return structured errors, never raise for expected business outcomes |
| Persistence | Platform task store in-memory; each agent owns tables | Leave domain tables must be Agent02-owned with `leave_` prefix |
| Concurrency | Single-process dict writes fine; Gunicorn ×4 ⇒ 4 separate stores | Leave reservations must live in PostgreSQL with row locks, never in `_task_store` |
| Tracing | `history` list of step dicts; no trace IDs | Add `conversation_id`/`request_id` in context and echo in audit events |

### 4.3 Tool / LLM access

Kilo Gateway is the only LLM path (`get_kilo_client().chat(messages, model, temperature, max_tokens, response_format)`), with truthful statuses and no fake fallback. Agent02 must call it through this client only. There is no generic tool-execution framework: each agent declares `TOOLS` metadata and implements tools itself (e.g., `agent_03/tools.py`). **No new generic tool framework is proposed**; Agent02 will follow the existing per-agent tools convention and add a thin deterministic service layer.

---

## 5. Current Agent 02 Status

| Item | Finding | Status |
|---|---|---|
| Class | `Agent02(BaseAgent)` in `backend/app/agents/agent_02/agent.py` 16–50 | PLACEHOLDER |
| `agent_id` / name | `agent_02` / `Vacation Requests`; catalog entry at `catalog.py` 83–100 | VERIFIED |
| `implementation_status` | `pending_configuration` in class and catalog | VERIFIED |
| `execute()` | Dict check then `pending_configuration` with `input_received` | VERIFIED |
| Schemas | `schemas.py` — `Agent02Input/Output` generic placeholders | PLACEHOLDER |
| Tools | `tools.py` — empty `TOOLS` list | PLACEHOLDER |
| Tests | No dedicated test module; covered only by `tests/integration/test_all_agents_integration.py` | VERIFIED |
| Frontend | Generic agent page + TBD profile (`profiles.js` 38–55) | PLACEHOLDER |
| Leave domain | No tables, no policies, no employee/team data in backend | MISSING |
| Authorization | None | MISSING |

Conclusion: Agent 02 is **a registered, truthful placeholder** — not a partial implementation. It can be replaced inside its existing directory without touching other agents except the catalog, API, and frontend registration points.

---

## 6. Technology Stack and Architecture Constraints

| Layer | Existing | Agent 02 decision |
|---|---|---|
| Backend | Python 3.11.9, Flask 3.0, Pydantic 2.10 | Reuse; no FastAPI |
| Orchestration | LangGraph 1.2.25 platform graph | Reuse platform graph; Agent02 has a **private internal graph** inside `execute` (not a second orchestrator) |
| LLM | Kilo Gateway only | Reuse; no direct provider calls |
| Database | SQLAlchemy 2.0, PostgreSQL (pgvector image), SQLite fallback in agents | Reuse pattern: Agent02-owned `DeclarativeBase`, `leave_` prefix |
| Migrations | None | **PROPOSED NEW**: Alembic (justified in §33.3) |
| Background | APScheduler standalone; Redis declared but unused | Reuse APScheduler-style worker for outbox; **do not** make Celery mandatory |
| Queue/outbox | None | Implement DB-backed outbox (§28) |
| Frontend | Vanilla JS ES6 + Vite, hash routing | Reuse; new page under `frontend/src/agents/vacation_requests/` |
| Deployment | Docker Compose + Nginx + Gunicorn ×4 | Reuse; add scheduler worker service only if needed |
| Auth | None | **PROPOSED NEW** minimal shared auth (prerequisite) |

**Restrictions honoured:** no React/FastAPI/second service/second DB/second orchestrator/direct LLM provider/RAG or pgvector "because AI"/new deps without justification. pgvector and embeddings are explicitly **not** required: leave decisions use structured employee, policy, calendar, and ledger data.

---

## 7. Reuse vs. New Components Analysis

| Capability | Reuse or New | Evidence / rationale |
|---|---|---|
| Cross-agent orchestration | **Reuse** `CentralOrchestrator` + platform LangGraph | Single orchestrator rule; already routes all six |
| Agent registration | **Reuse** `BaseAgent` auto-registration + catalog + registry | No second registry allowed |
| Shared state | **Reuse/extend minimally** `AgentState` with optional `context` (§33.1) | Actor identity cannot fit `input` because agents 03/04 use `extra="forbid"` |
| LLM | **Reuse** `KiloGatewayClient` | Exclusive gateway |
| Logging/errors/settings | **Reuse** `core/*` | No duplication |
| Persistence pattern | **Reuse pattern, new tables** | Each agent owns its schema; `leave_` prefix avoids collisions |
| Migration tooling | **NEW** Alembic | No versioning exists; data migration and rollback required |
| Auth/permissions | **NEW (shared)** | No auth exists; autonomous writes require it |
| Leave policy engine | **NEW (Agent02)** | No domain code exists |
| Conflict engine | **NEW (Agent02)** | Requirement specific to leave |
| Balance ledger | **NEW (Agent02)** | Authoritative accounting needed |
| Work calendar | **NEW (Agent02)** | Date/workday logic needed |
| Outbox/notifications | **NEW (shared-safe, Agent02-owned table)** | Existing SMTP tool (`agent_06/tools.py`) is fire-and-forget; not durable |
| Frontend page | **NEW (Agent02)** within existing SPA | Dedicated pages pattern exists (`customer_complaints`, `cv_role`) |

---

## 8. Target Architecture

```mermaid
flowchart TD
    FE[Existing Vanilla JS SPA] -->|POST /api/tasks| API[Existing Flask API]
    API --> ORCH[Existing CentralOrchestrator]
    ORCH --> G[Existing platform LangGraph]
    G --> NODE[agent_agent_02 node]
    NODE --> A02[Agent02.execute / internal graph]

    subgraph A02_INTERNAL[Agent 02 internals - NEW]
      A02 --> U[Understand + extract]
      U --> C[Load authorized context via PermissionGuard]
      C --> P[Policy + Work Calendar]
      P --> B[Balance Ledger Service]
      B --> T[Team Availability]
      T --> CF{Conflict?}
      CF -->|no| D[Decision Engine]
      CF -->|yes| CE[Conflict Engine: enumerate feasible]
      CE --> LLM[Kilo Gateway: bounded selection + explanation]
      LLM --> V[Deterministic Validator + Authorization Guard]
      D --> V
      V --> X[Transactional Execution + Ledger posting]
      X --> OB[(Outbox)]
      X --> AU[(Audit Log)]
    end

    OB --> W[APScheduler-style worker - NEW]
    W --> SMTP[Existing SMTP integration pattern]
    AU --> DB[(PostgreSQL leave_* tables - NEW)]
    B --> DB
    T --> DB
    OH[HR human review UI] --> API
```

**Ownership of the final enforceable decision:** the **Decision Engine + Authorization Guard + deterministic Validator** — not the LLM. The LLM proposes a selection and an explanation; it cannot approve, write, calculate balances, or grant permissions.

---

## 9. Agent 02 Internal Responsibilities and Components

| Component | Responsibility | Owner |
|---|---|---|
| `Agent02` (`BaseAgent`) | Contract adapter; receives `input`/context, runs internal graph, returns structured dict | Agent02 |
| Internal LangGraph | Orchestrates domain steps inside one `execute` call | Agent02 |
| Intent/Extraction adapter | NL → structured draft request; never authoritative | Agent02 + Kilo |
| `PermissionGuard` (shared) | Resolves authenticated actor, role, tenant, scopes; denies by default | Platform |
| `PolicyEngine` | Effective-dated rules, eligibility, notice period, hard constraints | Agent02 |
| `WorkCalendarService` | Date interpretation, working days, holidays, duration | Agent02 |
| `BalanceLedgerService` | Authoritative balances/reservations/consumption | Agent02 |
| `TeamAvailabilityService` | Coverage rules, approved absences, capacity | Agent02 |
| `ConflictResolutionEngine` | Feasible candidate enumeration + versioned scoring | Agent02 |
| `DecisionEngine` | Maps validated outcomes to one of 4 decision levels | Agent02 |
| `Validator` | Deterministic re-check of any candidate decision | Agent02 |
| `ExecutionService` | Transactional writes, idempotency, row locks | Agent02 |
| `AuditService` | Immutable decision/action events | Agent02/shared conventions |
| `OutboxService` | Durable notification events | Agent02 |

---

## 10. Complete Business Workflows

### 10.1 Main workflow (Mermaid)

```mermaid
flowchart TD
    S[Employee sends natural-language request] --> U[Agent_02: intent + extraction]
    U --> M{Required fields present?}
    M -->|no| NEED[Ask for missing information - Level 3]
    M -->|yes| CTX[Load employee, team, policy version, calendar]
    CTX --> AUTH[PermissionGuard: actor may submit for this employee?]
    AUTH -->|denied| DENY[Reject + audit]
    AUTH -->|ok| POL[Policy + eligibility validation]
    POL -->|hard violation| REJ[Reject with reason - Level 1]
    POL -->|ok| BAL[Authoritative balance + projected balance]
    BAL -->|insufficient| ALT[Level 3 alternative or Level 4]
    BAL -->|ok| CAL[Work-calendar duration]
    CAL --> TEAM[Existing requests + team coverage]
    TEAM --> CONF{Operational conflict?}
    CONF -->|no| L1[Level 1 autonomous approval]
    CONF -->|yes| L2[Level 2 conflict engine]
    L1 --> DEC[Structured decision]
    L2 --> DEC
    DEC --> VAL[Deterministic validator + Authorization Guard]
    VAL -->|invalid| ESC[Level 4 human review]
    VAL -->|valid| EXEC[Transaction: reserve/consume + request + audit + outbox]
    EXEC --> NOTIFY[Outbox -> notifications]
    EXEC --> RESP[Explain decision to employee]
    NEED --> RESP
    REJ --> RESP
    ALT --> RESP
    ESC --> RESP
```

### 10.2 Alternative flows

| Flow | Sequence (summary) |
|---|---|
| Modification | Authenticated request → load original → re-run policy/balance/coverage for new dates → release old reservation and reserve new **in one transaction** → audit both operations → notify |
| Cancellation | Create separate `cancellation_request` (§15) → authorize → compute used vs unused days → release only unused reservation → never restore consumed days → notify |
| Alternative proposal | Conflict engine produces candidate dates → employee accepts/rejects via `respond_to_alternative` → accepted re-enters validation/execution; rejected re-enters conflict analysis or human review |
| Rejected request | Deterministic rejection with policy code + evidence → audit → notify; no ledger entry |
| Human review | Level 4 → create review case with frozen evidence snapshot → notify reviewer → authorized decision recorded → revalidate → execute or reject |
| Insufficient information | Level 3 → `NEEDS_INFORMATION` with explicit field list → no reservation created → conversation state persisted |
| Failure/retry | Gateway/DB/outbox failure → no unvalidated approval; retry with bounded backoff; idempotency key prevents duplicate writes |
| Commencement/completion | Scheduled state transition `APPROVED → IN_PROGRESS → COMPLETED` with `RESERVE → CONSUME` at commencement; never re-grant automatically |
| Retroactive/exceptional | Always Level 4 (mandatory escalation) unless a validated policy explicitly allows bounded retroactive approval; policy version recorded |
| Appeal | Employee appeal → review case → authorized human decision → optional override with revalidation → audit both original and new decision |

### 10.3 Key sequence diagrams

**Autonomous approval (Level 1):**

```mermaid
sequenceDiagram
    participant E as Employee/SPA
    participant API as Flask API + PermissionGuard
    participant O as Platform Orchestrator
    participant A as Agent02 internal graph
    participant DB as leave tables
    participant OB as Outbox worker

    E->>API: POST /api/tasks (agent_02, message)
    API->>API: resolve principal, inject context
    API->>O: submit_task(input, context)
    O->>A: execute_with_context(input, context)
    A->>DB: read employee, policy version, balance, calendar
    A->>A: deterministic validation (no conflict)
    A->>DB: BEGIN; lock balance; revalidate; insert request+ledger+audit+outbox; COMMIT
    A-->>O: structured APPROVED result
    O-->>API: 202 task result
    API-->>E: decision + explanation
    OB->>DB: claim outbox event
    OB->>E: notification (dedupe by event_id)
```

**Conflicting requests (Level 2):**

```mermaid
sequenceDiagram
    participant E1 as Employee A
    participant E2 as Employee B
    participant A as Agent02 conflict engine
    participant K as Kilo Gateway
    participant DB as leave tables

    E1->>A: request 14 Dec
    E2->>A: request 14 Dec
    A->>DB: group requests; snapshot capacity in txn
    A->>A: hard validation + enumerate feasible allocations
    A->>K: select from feasible list only + explanation
    K-->>A: selected_candidate_id + explanation
    A->>A: deterministic validator re-checks membership/constraints
    A->>DB: BEGIN; lock balance/capacity; RESERVE winner; audit; outbox; COMMIT
    A-->>E1: APPROVED
    A-->>E2: ALTERNATIVE_PROPOSED (15 Dec)
    E2->>A: accept alternative
    A->>DB: revalidate then RESERVE + audit
```

**Human escalation (Level 4):**

```mermaid
sequenceDiagram
    participant E as Employee
    participant A as Agent02
    participant DB as leave tables
    participant H as HR/manager (authorized)

    E->>A: exceptional/retroactive request
    A->>DB: read policy + context; validator fails hard constraint or no feasible allocation
    A->>DB: INSERT review case + immutable evidence snapshot; NO reservation
    A-->>E: HUMAN_REVIEW with reference
    H->>DB: GET /api/agents/leave/reviews
    H->>A: authorized decision with reason
    A->>A: revalidate coverage + balance + authority
    alt valid
        A->>DB: BEGIN; approve/reject; ledger if approve; audit both decisions; COMMIT
    else invalid
        A->>DB: decline override with reason + audit
    end
    A-->>E: final decision + reason
```

---

## 11. Autonomous Decision Model

| Level | Situation | Behaviour | Authority |
|---|---|---|---|
| 1 — Autonomous Approval | All hard constraints pass, no conflict, actor authorized, auto-approval enabled in effective policy | Validate → reserve/consume transactionally → notify → audit | Agent02 execution identity within configured limits |
| 2 — Autonomous Conflict Resolution | Conflict exists; ≥1 feasible allocation within coverage and policy limits | Enumerate feasible candidates → bounded LLM selection → deterministic validation → execute → explain | Agent02, only if configuration enables it for this team/category |
| 3 — Conditional Decision | Missing fields, ambiguous dates, alternative dates need employee agreement | Ask/propose; persist pending state; no write to balances | Agent02 conversational only |
| 4 — Human Escalation | Policy exception, authority violation, no feasible allocation, sensitive category, retroactive request, stale/invalid AI decision, kill switch active | Create review case with evidence; wait for authorized human; never auto-approve | HR/manager role |

### 11.1 Responsibility separation (mandatory)

| Concern | LLM | Deterministic component |
|---|---|---|
| Parse natural language / extract draft fields | ✅ | schema validates |
| Decide authoritative balance | ❌ | `BalanceLedgerService` |
| Compute workdays/duration | ❌ | `WorkCalendarService` |
| Decide eligibility/policy version | ❌ | `PolicyEngine` |
| Enumerate feasible allocations | ❌ (may score/explain) | `ConflictResolutionEngine` |
| Select among feasible allocations | ✅ **bounded** | validator can veto |
| Authorize | ❌ | `PermissionGuard` |
| Write DB / post ledger | ❌ | `ExecutionService` |
| Change policy/weights | ❌ | authorized human only |
| Write/alter audit | ❌ | `AuditService`, append-only |
| Invent employee/calendar/policy data | ❌ | source systems only |

**Final enforceable decision owner:** `DecisionEngine` + `Validator` + `PermissionGuard`; the LLM output is an *advisory recommendation* until all three pass.

---

## 12. Conflict Resolution Design

### 12.0 Conflict Resolution Engine (Mermaid)

```mermaid
flowchart TD
    R[Overlapping requests in window] --> G[Group by team/date/role]
    G --> S[Snapshot approved reservations + capacity IN ONE TRANSACTION]
    S --> H{All hard constraints pass?}
    H -->|no| P[Policy conflict: deterministic reject or Level 4]
    H -->|yes| E[Enumerate feasible allocations]
    E --> F{Any feasible allocation?}
    F -->|no| L4[HUMAN_REVIEW - no reservation]
    F -->|yes| SCORE[Score with versioned weights - deterministic]
    SCORE --> LLM[Select ONE from feasible list + explanation - Kilo]
    LLM --> V{Validator: candidate in feasible set + constraints hold?}
    V -->|no| FB[Fallback to top deterministic score + AI_INVALID_SELECTION audit]
    V -->|yes| EXEC[Transaction: lock balance + capacity, revalidate, RESERVE, audit, outbox]
    FB --> EXEC
    EXEC --> ALT[Alternatives for unselected employees]
    P --> AUDIT[(Immutable decision + audit)]
    L4 --> AUDIT
    EXEC --> AUDIT
```

### 12.1 Two conflict classes

| Class | Examples | Handling |
|---|---|---|
| **Policy conflict** (hard) | Insufficient balance, invalid dates, ineligible type, prohibited period, missing mandatory document, outside authority | Deterministic rejection or Level 4; **never** overridable by AI reasoning |
| **Operational conflict** (soft/allocative) | Overlapping requests exceeding coverage, same critical role absent twice, competition with approved reservations | Level 2 bounded autonomous resolution |

### 12.2 Hard constraints vs. configurable policy vs. technical invariants

| Constraint | Type | Configurable? | Enforcement |
|---|---|---|---|
| Leave type exists and is active for effective date | Business policy | Yes (effective-dated) | `PolicyEngine` |
| Employee eligibility (tenure, status) | Business policy | Yes | `PolicyEngine` |
| Balance sufficient at request time | Data invariant | No | Ledger, row-locked |
| Valid date range, no past-only retroactive bypass | Technical invariant | No | Schema + `WorkCalendarService` |
| Minimum team coverage / max simultaneous absences | Business policy | Yes (versioned) | `TeamAvailabilityService` |
| Existing approved reservations honoured | Technical invariant | No | Ledger + unique capacity check |
| Approval authority boundary (who may approve) | Business/security policy | Yes, human-approved | `PermissionGuard` |
| Statutory minimums | External/legal | After legal review | `PolicyEngine` with verified jurisdiction |
| Idempotency uniqueness | Technical invariant | No | DB unique constraints |
| Non-negative available balance | Technical invariant | No | DB check + transaction |

### 12.3 Conflict engine steps

1. Group overlapping requests by `(team_id, leave_date, role/criticality group)` inside a configurable collection window.
2. Snapshot approved reservations and capacity from the same DB transaction.
3. Enumerate feasible allocations (small combinatorial space for typical teams; no solver dependency justified).
4. Score each feasible allocation with **versioned** weights (§13).
5. Ask Kilo Gateway (structured output) to select one feasible candidate and produce an explanation; provide only the candidate list and non-PII evidence.
6. Deterministic validator re-checks hard constraints and that the selected candidate ID is in the feasible set; on invalid output, fall back to highest deterministic score and record an `AI_INVALID_SELECTION` audit anomaly.
7. Execute with row locks and idempotency; revalidate immediately before commit.
8. Persist decision, policy version, weights version, candidate set, selected ID, explanation, and actor identity.

### 12.4 Worked example (illustrative numbers only — NOT approved policy)

**Initial data:** Team ENG has 4 engineers; configured minimum coverage = 3 (so at most 1 absence/day). Approved: none in the window. Requests: Alice (2026-12-14, annual, submitted 09:00), Bob (2026-12-14, annual, 09:05), Cara (2026-12-15, annual, 09:10). All balances sufficient; all eligible; no holidays on those dates.

1. **Context:** team capacity 4, min coverage 3 → capacity 1 absence/day; role criticality identical.
2. **Hard validation:** all three pass policy, balance, dates.
3. **Feasible candidates:** {Alice 14th + Cara 15th}, {Bob 14th + Cara 15th}, {Alice 14th only}, {Bob 14th only}, {Cara 15th only}.
4. **Priority scoring (version `v1`, proposed):** earlier submission +0.3 weight; historical fairness (fewer approved leave days this quarter) +0.3; stated flexibility +0.2; coverage impact +0.2. Alice has earlier time and lower recent leave usage; Cara is the only 15th requester.
5. **AI selection:** given only the feasible list and non-PII features, model chooses {Alice 14th, Cara 15th} and explains "earlier submission and fairer distribution; Bob offered 16th".
6. **Deterministic validation:** candidate is in feasible set; coverage ≥3 on both days; balances sufficient; authority within limits → passes.
7. **Result:** Alice approved 14th, Cara approved 15th, Bob `ALTERNATIVE_PROPOSED` for 16th; reservations posted for Alice/Cara only.
8. **Alternatives:** Bob sees proposed 16th with coverage confirmation; accept → revalidate → reserve; reject → re-enter conflict analysis.
9. **Audit:** one decision record per request with `conflict_group_id`, candidate set hash, weights version `v1`, model/provider (Kilo), selected ID, explanation, actor `agent_02_exec`, policy version, timestamps.
10. **No feasible allocation** (e.g., two critical roles each sole maintainer request same day): all requests → `HUMAN_REVIEW`, no reservation, reviewers notified.

**Late-arriving request:** never revokes an approved reservation; it joins a new conflict group for remaining capacity, or becomes `ALTERNATIVE_PROPOSED` / `HUMAN_REVIEW`.

---

## 13. Conflict Optimization and Fairness

| Factor | Why | Data needed | Hard/soft | Configurable | Anti-bias measure | Explanation |
|---|---|---|---|---|---|---|
| Submission time | Predictable first-come fairness | `submitted_at` (UTC) | Soft | Yes | Clock source server-side | "Earlier request" |
| Historical distribution | Prevents repeat advantage | Aggregated approved days per employee/quarter | Soft | Yes | Aggregate only; no salary/performance | "Lower recent leave usage" |
| Employee flexibility | Reduces conflict cost | Employee-stated alternative dates | Soft | Yes | Voluntary, recorded explicitly | "Accepted alternative" |
| Role/business criticality | Coverage risk | Role code, configured criticality | Soft (can be hard if policy says) | Yes | Configured by HR, not LLM | "Coverage impact" |
| Coverage requirement | Operational safety | Team size, min coverage | Hard | Yes (versioned) | Deterministic | "Minimum coverage maintained" |
| Existing approved commitments | Stability | Reservations ledger | Hard | No | DB-enforced | "Existing approval protected" |
| Seniority/tenure | Eligibility only | Hire date | Hard where policy says | Yes | Not used as preference unless approved | "Eligible under policy" |
| **Excluded** | — | — | — | — | Never use gender, age, nationality, religion, disability, marital/family status, salary, performance ratings, personal judgements | — |

**Tie-breaking (reproducible):** score → `submitted_at` ascending → `employee_id` ascending → `request_id` ascending. **No solver dependency:** feasible-set enumeration is bounded by team size and config; add an optimizer only if measured scale justifies it (§6 constraint).

---

## 14. Leave Request State Machine

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> VALIDATING: system
    VALIDATING --> NEEDS_INFORMATION: missing fields
    NEEDS_INFORMATION --> VALIDATING: employee supplies info
    VALIDATING --> CONFLICT_ANALYSIS: operational conflict
    VALIDATING --> DECISION_PENDING: no conflict
    CONFLICT_ANALYSIS --> DECISION_PENDING: feasible allocation
    CONFLICT_ANALYSIS --> ALTERNATIVE_PROPOSED: feasible alternative
    CONFLICT_ANALYSIS --> HUMAN_REVIEW: no feasible allocation
    DECISION_PENDING --> APPROVED: validator + guard pass
    DECISION_PENDING --> REJECTED: policy rejection
    DECISION_PENDING --> HUMAN_REVIEW: exception
    ALTERNATIVE_PROPOSED --> VALIDATING: employee accepts
    ALTERNATIVE_PROPOSED --> HUMAN_REVIEW: employee rejects / expires
    HUMAN_REVIEW --> APPROVED: authorized human approves
    HUMAN_REVIEW --> REJECTED: authorized human rejects
    APPROVED --> IN_PROGRESS: leave start date reached
    APPROVED --> CANCELLED: approved cancellation
    IN_PROGRESS --> COMPLETED: leave end date reached
    IN_PROGRESS --> CANCELLED: partial cancellation (used days preserved)
    COMPLETED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

| From | To | Trigger | Actor | Preconditions | Side effects | Ledger | Audit event | Retry / idempotency | Next states |
|---|---|---|---|---|---|---|---|---|---|
| `SUBMITTED` | `VALIDATING` | intake accepted | Agent02 | actor authorized | evidence snapshot | none | `SUBMITTED` | same key returns original | NEEDS_INFORMATION, CONFLICT_ANALYSIS, DECISION_PENDING |
| `VALIDATING` | `NEEDS_INFORMATION` | missing fields | Agent02 | field list known | question stored | none | `NEEDS_INFORMATION` | idempotent by request_id | VALIDATING |
| `VALIDATING` | `DECISION_PENDING` | checks pass | Agent02 | policy/balance/calendar ok | decision record | none | `VALIDATED` | — | APPROVED, REJECTED, HUMAN_REVIEW |
| `VALIDATING` | `CONFLICT_ANALYSIS` | operational conflict | Agent02 | conflict group open | group snapshot | none | `CONFLICT_DETECTED` | group id stable | DECISION_PENDING, ALTERNATIVE_PROPOSED, HUMAN_REVIEW |
| `DECISION_PENDING` | `APPROVED` | validation + guard pass | Agent02 exec identity | idempotency key free | reserve/consume schedule | RESERVE | `APPROVED` | unique `(request_id, operation)`; retry returns snapshot | IN_PROGRESS, CANCELLED |
| `DECISION_PENDING` | `REJECTED` | hard policy failure | Agent02 | reason code | no reservation | none | `REJECTED` | idempotent | terminal |
| `HUMAN_REVIEW` | `APPROVED`/`REJECTED` | human decision | HR/manager role | reviewer authorized | revalidate coverage/balance | RESERVE on approve | `HUMAN_DECISION` | unique review decision key | IN_PROGRESS/CANCELLED or terminal |
| `APPROVED` | `IN_PROGRESS` | scheduled | worker | start date reached | calendar active | RESERVE→CONSUME | `LEAVE_STARTED` | idempotent daily job | COMPLETED, CANCELLED |
| `IN_PROGRESS` | `COMPLETED` | scheduled | worker | end date reached | reservation closed | CONSUME finalised | `LEAVE_COMPLETED` | idempotent | terminal |
| any active | `CANCELLED` | approved cancellation | authorized actor | separate cancellation case | release unused only | RELEASE (unused) | `CANCELLED` | cancellation id unique | terminal |

**Balance impact rule:** a `RESERVE` reduces `available` and increases `reserved`; at commencement `CONSUME` moves days from `reserved` to `consumed` without changing total granted; `COMPLETED` leaves consumed intact. No transition ever increases available except `RELEASE`, `ADJUSTMENT`, or a separately authorized `REVERSAL`.

---

## 15. Cancellation Lifecycle (independent)

```mermaid
stateDiagram-v2
    [*] --> CANCEL_PENDING
    CANCEL_PENDING --> CANCEL_AUTHORIZED: PermissionGuard + owner/manager check
    CANCEL_AUTHORIZED --> CANCEL_EXECUTING: safe reversal calculation
    CANCEL_EXECUTING --> CANCEL_COMPLETED: release unused reservation
    CANCEL_EXECUTING --> CANCEL_PARTIAL: in-progress leave: release future days only
    CANCEL_AUTHORIZED --> CANCEL_REJECTED: unauthorized / policy forbids
    CANCEL_COMPLETED --> [*]
    CANCEL_PARTIAL --> [*]
    CANCEL_REJECTED --> [*]
    CANCEL_PENDING --> CANCEL_EXPIRED: TTL / abandoned
    CANCEL_EXPIRED --> [*]
```

| Situation | Behaviour |
|---|---|
| Approved, before start | Release full reservation; original request → `CANCELLED`; available balance restored via `RELEASE`; used days none |
| Already in progress | Release only future unused days; already-consumed days remain consumed; request stays `IN_PROGRESS` with a partial-cancellation record (or `CANCELLED` only if policy permits) — **never overwrite original approval** |
| Partially used | Same as above; ledger posts `RELEASE` for unused portion only |
| Completed | Cancellation request rejected with reason; no ledger entry; original approval and audit unchanged |
| Rejected cancellation | `CANCEL_REJECTED`, reason, actor, policy version audited |
| Expired/abandoned | `CANCEL_EXPIRED` after configured TTL; no state change to original request |
| Unsafe reversal | If dependent reservations/consumption exist such that reversal would create invalid balances, require an authorized `ADJUSTMENT` instead of `REVERSAL` |

**Technical rule:** cancellation is a **separate table with its own idempotency key**; the leave request keeps its original status and history. This directly satisfies the requirement not to overwrite approved/in-progress requests with `CANCELLATION_PENDING`.

---

## 16. Leave Policy and Accrual Design

- `leave_policy` rows are **effective-dated and immutable**: change = new version row, never an in-place edit. Each decision records `policy_version_id`.
- `leave_type` rows define annual, sick, bereavement, marriage, maternity, etc. **Codes are proposed placeholders**; final list awaits owner approval (§38).
- Eligibility: employment status, tenure/service year, probation restrictions, notice period, documentation requirements — all configured, not invented.
- Accrual: support both **monthly** (increment on accrual date) and **annual-upfront** (grant on entitlement date) modes; effective dates; midyear proration; service-year calculation from hire date; explicit rounding rule; leap-year handling; carry-over with cap and expiry; termination handling; retroactive corrections via `ADJUSTMENT` with authorization.
- Unknown values remain `UNRESOLVED` in §38 with configurable defaults; **no numeric entitlement is treated as approved**. The New Employee prototype numbers (§2.2) may seed a *sandbox only*.

**Policy decision register (partial):** see §38 for the complete list.

---

## 17. Work Calendar and Leave Calculation Engine

| Concern | Rule | Configurable | Invariant |
|---|---|---|---|
| Date interpretation | Store `date` (no time) for leave days; timestamps UTC for events | Timezone per employee/location (if supported) | Date ranges valid |
| Working days | Configurable weekmask (e.g., Mon–Fri or Sun–Thu) | Yes | — |
| Public/company holidays | Effective-dated `company_holiday` table, optional region | Yes | — |
| Inclusive/exclusive | Leave duration counts working days between start and end inclusive | Yes | Consistent across engine |
| Business vs calendar days | Ledger posts **working days** only (proposed pending policy approval) | Yes | — |
| Half-day leave | **UNRESOLVED** — excluded from release 1 unless approved; if included, use 0.5 units with explicit ledger support | Yes | — |
| Overlapping periods | Reject duplicates; overlapping requests join conflict analysis | No | No double booking |
| Calendar version changes | Holidays changed after approval do **not** rewrite historical decisions; new decisions use current effective version | Yes | Historical stability |
| DST | Date-only arithmetic avoids DST; event timestamps UTC | No | — |
| Timezone boundaries | Employee's configured timezone decides "today" for relative dates; stored as date + UTC audit timestamp | Yes | — |

**Separation of concerns:** (1) parse/interpret dates → (2) enumerate working days → (3) compute duration → (4) post ledger → (5) reserve/consume. These are five distinct functions, testable independently.

**Required test cases:** weekend-only range → 0 working days; range spanning holiday; inclusive both ends; leap year Feb 29; DST transition week (timestamps); timezone near midnight; overlapping ranges; half-day if in scope; holiday added after approval.

---

## 18. Legal and Company Policy Separation

| Layer | Source | Who approves | enforcement |
|---|---|---|---|
| Statutory minimums | Jurisdiction law, **not yet identified** | Legal/company representative | Only after verification; recorded as `statutory_policy` version |
| Company policy | Owner-provided policy documents | HR/company owner | `leave_policy` effective-dated versions |
| Technical invariants | Engineering | Platform team | DB constraints + code |

The repository contains **no verified jurisdiction**. `agents/new_employee/data/documents/doc-002-leave-policy.md` is illustrative and must not be treated as legal fact. Every statutory item is **BLOCKED / UNRESOLVED** pending legal review (§38). Policy records must store `source`, `version`, `effective_from/to`, `approved_by`, `config_change_id`; historical decisions keep their original version pointer so later changes never silently rewrite them.

---

## 19. Leave Balance and Ledger

### 19.1 Ledger model (append-only)

Entries: `GRANT`, `RESERVE`, `RELEASE`, `CONSUME`, `ADJUSTMENT`, `REVERSAL`.

```
available(employee, type) = SUM(GRANT.delta_available)
                          + SUM(ADJUSTMENT.delta_available)
                          + SUM(REVERSAL.delta_available)
                          - SUM(RESERVE.delta_available)
                          + SUM(RELEASE.delta_available)
                          - SUM(CONSUME.delta_available)
reserved  = SUM(RESERVE.delta_reserved) - SUM(RELEASE.delta_reserved) - SUM(CONSUME.delta_reserved)
consumed  = SUM(CONSUME.delta_consumed)
```

| Invariant | Enforcement |
|---|---|
| `available >= 0` for every employee/type | DB check + transaction abort |
| `reserved >= 0`, `consumed >= 0` | DB check |
| `GRANT >= 0`; `RESERVE`/`CONSUME` > 0 | Check constraint by entry type |
| One ledger entry per business operation per idempotency key | Unique `(idempotency_key, operation)` |
| All entries for one decision posted in one transaction | `ExecutionService` |
| Reversal only when no dependent reservation/consumption | Validator; otherwise `ADJUSTMENT` with human approval |
| Balance summary cache (if introduced) reconciled nightly | Sum of ledger vs cached; drift alert |

**Concurrency:** lock the employee+type balance row (`SELECT ... FOR UPDATE`) before posting; fixed lock order (balance rows ascending, then request row) to avoid deadlocks; bounded lock timeout with retry; revalidate capacity/authority inside the transaction, not before it.

---

## 20. PostgreSQL Data Model and ERD

No migrations exist; proposed tables use a private `DeclarativeBase` and `leave_` prefix, matching `models/email.py` and `models/meeting.py`.

```mermaid
erDiagram
    EMPLOYEE ||--o{ LEAVE_REQUEST : submits
    EMPLOYEE ||--o{ LEAVE_BALANCE_SUMMARY : has
    EMPLOYEE }o--|| TEAM : belongs_to
    TEAM ||--o{ COVERAGE_RULE : defines
    LEAVE_TYPE ||--o{ LEAVE_POLICY_VERSION : governed_by
    LEAVE_POLICY_VERSION ||--o{ LEAVE_REQUEST : evaluated_under
    LEAVE_REQUEST ||--o{ LEDGER_ENTRY : produces
    LEAVE_REQUEST ||--o| CANCELLATION_REQUEST : cancelled_by
    LEAVE_REQUEST ||--o{ APPEAL : appealed_by
    LEAVE_REQUEST ||--o| DECISION_RECORD : decided_by
    CONFLICT_GROUP ||--o{ LEAVE_REQUEST : groups
    CONFLICT_GROUP ||--o{ CONFLICT_CANDIDATE : offers
    DECISION_RECORD ||--o{ AUDIT_EVENT : emits
    LEAVE_REQUEST ||--o{ OUTBOX_EVENT : emits
    COMPANY_HOLIDAY ||--o{ WORK_CALENDAR : included_in
    APPROVAL_HISTORY ||--o{ LEAVE_POLICY_VERSION : approves
```

### 20.1 Proposed schema (all NEW; `tenant_id` included wherever the platform later supports it)

| Table | Purpose | Key fields / types | Keys & constraints | Mutability | Authority |
|---|---|---|---|---|---|
| `leave_employees` | Mirrored employee master (ID, team, role, status, hire date, timezone) | `employee_id PK`, `team_id FK`, `role_code`, `employment_status`, `hire_date date`, `timezone` | Unique `employee_id`; FK team | Synced from HRIS (source=external) | HRIS authoritative |
| `leave_teams` | Team master | `team_id PK`, `lead_employee_id`, `name` | PK | Sync | HRIS |
| `leave_types` | Leave catalogue | `code PK`, `active bool`, `requires_document bool` | PK | Versioned | HR |
| `leave_policy_versions` | Effective-dated policy | `id PK`, `leave_type_code FK`, `version`, `effective_from/to`, `accrual_mode`, `rules JSONB`, `approved_by`, `source` | Unique `(leave_type_code, version)`; check date order | Immutable | HR/legal |
| `leave_requests` | One employee leave case | `request_id PK`, `employee_id FK`, `type_code FK`, `start_date`, `end_date`, `working_days`, `status`, `policy_version_id`, `conversation_id`, `idempotency_key` | Unique `idempotency_key`; index `(employee_id,status)`, `(start_date,end_date)` | Mutable status only | Agent02 domain |
| `leave_balance_summaries` | Cached summary | `employee_id`, `type_code`, `available`, `reserved`, `consumed`, `as_of` | PK `(employee_id,type_code)` | Derived, reconciled | Ledger authoritative |
| `leave_ledger` | Append-only postings | `id PK`, `employee_id`, `type_code`, `entry_type`, `delta_available/reserved/consumed`, `request_id FK`, `idempotency_key`, `actor`, `created_at` | Unique `idempotency_key`; check deltas by type | Immutable | Ledger |
| `leave_coverage_rules` | Team capacity | `id PK`, `team_id FK`, `min_coverage`, `critical_roles JSONB`, `effective_from/to` | Unique `(team_id,effective_from)` | Versioned | HR |
| `leave_conflict_groups` | Grouping | `group_id PK`, `window_start/end`, `team_id`, `status` | index dates | Mutable | Agent02 |
| `leave_conflict_candidates` | Feasible candidates | `id PK`, `group_id FK`, `allocation JSONB`, `score`, `weights_version`, `selected bool` | — | Immutable snapshot | Agent02 |
| `leave_decision_records` | Final decision + explanation | `id PK`, `request_id FK`, `level`, `candidate_id`, `explanation`, `policy_version`, `weights_version`, `model`, `validator_result`, `actor` | FK | Immutable | Decision engine |
| `leave_cancellation_requests` | Independent lifecycle | `cancellation_id PK`, `request_id FK`, `status`, `unused_days`, `actor`, `idempotency_key` | Unique key | Mutable status | Authorized actor |
| `leave_appeals` | Employee challenge | `appeal_id PK`, `request_id FK`, `status`, `reason`, `reviewer`, `decision`, `evidence_ref` | index status | Mutable | HR |
| `leave_approval_history` | Human approvals/overrides | `id PK`, `request_id`, `actor`, `decision`, `reason`, `policy_version` | — | Immutable | Human |
| `leave_audit_events` | Append-only audit | `id PK`, `entity_type/id`, `event`, `actor`, `context JSONB`, `created_at` | index `(entity_type,entity_id)` | Immutable | Platform |
| `leave_outbox` | Durable notifications | `id PK`, `event_type`, `payload JSONB`, `status`, `claimed_by`, `claim_token`, `lease_expires_at`, `attempts`, `available_at`, `last_error`, `delivered_at` | index status/available_at | Mutable claim fields | Agent02 worker |
| `leave_company_holidays` | Effective-dated holidays | `date`, `region`, `source`, `effective_version` | Unique `(date,region)` | Versioned | HR |
| `leave_idempotency` | Result snapshots | `key PK`, `scope`, `result_snapshot JSONB`, `created_at` | PK | Immutable | Execution service |

**Derived vs authoritative:** `leave_balance_summaries` is derived and reconcilable; `leave_ledger` is authoritative; `leave_requests.status` is the workflow authority; `leave_decision_records`/`leave_audit_events` are immutable history; `leave_outbox.claimed_by/lease` are mutable operational fields.

---

## 21. Data Initialization and Migration

1. **Sources:** HRIS is authoritative for employee/team/role/hire date/status. Existing leave balances and approved/pending requests must come from the current HR system export. Policies/calendars come from approved company documents.
2. **Import order:** teams → employees → leave types → policy versions → holidays → coverage rules → ledger `GRANT`/`ADJUSTMENT` imports → approved leave (with historical ledger) → pending requests → decision history.
3. **Validation report:** row counts, duplicates by natural key, missing manager/team, invalid dates, unknown leave type, negative balances, orphan requests, unreconciled ledger sums. Import is atomic per batch with a failure log and restart from checkpoint.
4. **Reconciliation:** for each employee/type, `SUM(ledger)` must equal imported balance summary; drift blocks cutover.
5. **Cutover:** freeze new writes in source → import → reconcile → run shadow comparisons → enable Agent02 in Simulation/Shadow only → later enable autonomous writes for pilot teams.
6. **Rollback:** keep source system writable until acceptance; restore DB snapshot; keep import manifest with source file hashes; never delete audit records.
7. **Ownership:** imported records carry `source_system`, `source_id`, `imported_at`, `import_batch_id`.

**Acceptance checklist:** counts match source; no duplicates; every approved request has matching ledger entries; balance sums reconcile; policy versions effective-dated; holiday calendar complete for the year; import report signed by HR owner.

---

## 22. LangGraph Design and AgentState Contract

### 22.1 Integration contract

- Registration: keep `class Agent02(BaseAgent)` with `agent_id="agent_02"`; update `implementation_status="ready"` in class and catalog **only at go-live**.
- Routing: platform graph already routes `agent_02` via `route_to_agent` → `agent_agent_02` node → `BaseAgent.get_registered("agent_02")()` → `execute(input)`; no graph-builder change for basic dispatch.
- Context: add optional `context` to `AgentState` and a default `BaseAgent.execute_with_context` (§33.1) so actor/tenant/conversation reach Agent02 without polluting other agents' `extra="forbid"` schemas.
- Return: structured dict with `agent_id`, `result`, `decision_level`, `request_id`, `status`, `explanation`, `data`, `audit_event_ids`; errors via `report_error`.
- Configuration: `LEAVE_AGENT_*` env vars via `settings.py`; priority/policy versions live in DB, not code.

### 22.2 Internal graph (Mermaid)

```mermaid
flowchart TD
    A[understand_request - LLM] --> B[validate_input - deterministic]
    B -->|missing| Q[propose_alternative / ask]
    B --> C[load_employee_context]
    C --> D[authorize_actor - PermissionGuard]
    D -->|denied| E[format_response - denied]
    D --> F[load_policy_and_calendar]
    F --> G[check_leave_balance]
    G --> H[check_existing_requests_and_coverage]
    H --> I{conflict?}
    I -->|no| J[generate_decision]
    I -->|yes| K[group_conflicts]
    K --> L[evaluate_conflict_candidates - deterministic]
    L --> M[bounded_llm_selection]
    M --> J
    J --> N[validate_decision + authorize_action]
    N -->|invalid| O[create_human_review]
    N --> P[execute_leave_operation - transaction]
    P --> Q2[notify_via_outbox + record_audit]
    Q2 --> R[format_response]
    Q --> R
    O --> R
    E --> R
```

### 22.3 Agent 02 state contract

```python
class LeaveAgentState(AgentState, total=False):  # inherits shared fields; does NOT redefine them
    conversation_id: str
    request_id: str
    actor: dict                    # authenticated principal from context (never from model output)
    draft_request: dict            # LLM extraction, UNTRUSTED until validated
    validated_request: dict        # deterministic
    policy_version_id: str
    calendar_result: dict
    balance_snapshot: dict
    coverage_snapshot: dict
    conflict_group_id: str
    feasible_candidates: list[dict]
    selected_candidate_id: str
    decision_level: str
    decision_record: dict
    execution_result: dict
    audit_event_ids: list[str]
```

| Field class | Fields | Trust |
|---|---|---|
| Shared (inherited) | `task_id`, `agent_id`, `input`, `output`, `status`, `error`, `metadata`, `history`, `current_step`, `permission_checked`, `registration_checked` | Platform-owned |
| New domain | fields above | Service-owned |
| **Never trusted from LLM** | `actor`, `policy_version_id`, `balance_snapshot`, `coverage_snapshot`, `feasible_candidates` membership, `decision_level`, `execution_result` | Must be produced/verified deterministically |
| Sensitive | `employee_id`, `employee_email`, medical/document flags, explanation text | Mask in logs; encrypt/PII-restrict in DB; redact per agent in `_task_store` |
| Persisted | `request_id`, `decision_level`, `decision_record`, `audit_event_ids`, `execution_result` | DB |
| Temporary graph-only | `draft_request`, `feasible_candidates`, `selected_candidate_id` | Not persisted except as decision snapshot |

**If `AgentState` must change:** only the optional `context` field (§33.1); all other fields are Agent02-local.

### 22.4 Graph node contract

| Node | Purpose | Reads | Writes | LLM? | Side effects | Errors/retry | Timeout | Next condition |
|---|---|---|---|---|---|---|---|---|
| `understand_request` | Extract draft intent/fields | `input.message` | `draft_request` | Yes | none | invalid output → clarification | gateway timeout | `validate_input` |
| `validate_input` | Pydantic + required fields | `draft_request`, `context` | `validated_request` | No | none | `NEEDS_INFORMATION` | — | load context or ask |
| `load_employee_context` | Authorized employee/team data | `actor`, `employee_id` | context snapshot | No | DB read | not found → human review | DB timeout | authorize |
| `authorize_actor` | PermissionGuard | `actor`, operation | `permission_checked` | No | none | deny → response | — | policy or denied |
| `load_policy_and_calendar` | Effective policy + holidays | dates | `policy_version_id`, `calendar_result` | No | DB read | missing policy → Level 4 | DB timeout | balance |
| `check_leave_balance` | Ledger snapshot | employee/type | `balance_snapshot` | No | DB read (locked later) | insufficient → Level 3/4 | DB timeout | coverage |
| `check_existing_requests_and_coverage` | Conflicts | team/date | `coverage_snapshot` | No | DB read | stale → re-read in txn | DB timeout | conflict branch |
| `group_conflicts` | Window grouping | requests | `conflict_group_id` | No | DB write (group) | duplicate group → reuse | — | evaluate |
| `evaluate_conflict_candidates` | Enumerate + score | coverage, policy, fairness | `feasible_candidates` | No | none | none feasible → Level 4 | — | LLM selection |
| `bounded_llm_selection` | Choose + explain from feasible list | candidates (non-PII) | `selected_candidate_id` | Yes | none | invalid → deterministic fallback + anomaly | gateway timeout | decision |
| `generate_decision` | Map to level | all snapshots | `decision_level`, `decision_record` | No | none | — | — | validate |
| `validate_decision` + `authorize_action` | Deterministic re-check | decision | validation result | No | none | invalid → human review | — | execute or review |
| `execute_leave_operation` | Transactional write | validated decision | `execution_result` | No | DB write, ledger, outbox, audit | rollback + retry by key | DB lock timeout | notify |
| `notify_via_outbox` + `record_audit` | Append events | execution | `audit_event_ids` | No | outbox/audit writes | outbox row remains for retry | — | format |
| `format_response` | Structured result | all | `output` | No | none | — | — | END |

**Idempotency:** every side-effecting node is idempotent by `(request_id, operation)`; retries return the stored snapshot rather than re-posting.

---

## 23. API Contracts

Existing style: unversioned `/api`, `{"success": bool, ...}` envelope, Pydantic schemas, 202 for task submit, 400/404 errors (`docs/API_CONTRACTS.md`). Agent-specific APIs mirror `/api/agents/email/*`.

### 23.1 Endpoint table (all NEW unless noted)

| Method | Route | Auth / permission | Request | Response | Errors | Idempotency | Audit / transaction |
|---|---|---|---|---|---|---|---|
| POST | `/api/tasks` (existing) with `agent_02` | authenticated employee; `leave:request:submit` | `{"agent_id":"agent_02","input":{"message":"...","conversation_id":"..."}}` | 202 + task result with decision | 400, 404, 202+failed | `conversation_id`+turn id | task + audit |
| POST | `/api/agents/leave/requests` | `leave:request:submit` | typed structured request | 201 + request record | 400/403 | `Idempotency-Key` | single txn |
| GET | `/api/agents/leave/requests/{id}` | owner, manager, HR | — | 200 + request | 403/404 | — | read audited |
| GET | `/api/agents/leave/requests` | owner/HR scoped | filters | 200 + list | 403 | — | read audited |
| GET | `/api/agents/leave/balance` | owner or HR with reason | `employee_id`, `type` | 200 + balance snapshot | 403/404 | — | read audited |
| GET | `/api/agents/leave/team-availability` | `leave:team:read` | team, dates | 200 + capacity (no PII) | 403 | — | read audited |
| PATCH | `/api/agents/leave/requests/{id}` | owner + `leave:request:modify` | new dates | 200 + updated | 403/409 | key | txn + audit |
| POST | `/api/agents/leave/requests/{id}/cancel` | owner/manager/HR | reason | 202 + cancellation id | 403/409 | cancellation key | separate txn |
| POST | `/api/agents/leave/alternatives/{id}/respond` | owner | accept/reject | 200 + decision | 403/409 | response key | txn if accepted |
| GET | `/api/agents/leave/reviews` | `leave:review:read` | filters | 200 + queue | 403 | — | read audited |
| POST | `/api/agents/leave/reviews/{id}/decision` | `leave:review:decide` | approve/reject + reason | 200 | 403/409 | review key | txn + audit |
| POST | `/api/agents/leave/appeals` | owner | reason/evidence | 201 | 403/409 | appeal key | audit |
| GET | `/api/agents/leave/appeals/{id}` | owner/reviewer | — | 200 | 403/404 | — | read audited |
| GET | `/api/agents/leave/requests/{id}/decision-history` | owner/HR | — | 200 + immutable history | 403 | — | read audited |
| GET/PATCH | `/api/agents/leave/policies` | `leave:policy:configure` | versioned payload | 200 | 403/409 | config key | new version + audit |
| GET/PATCH | `/api/agents/leave/conflict-settings` | `leave:config:conflict` | weights version | 200 | 403/409 | config key | new version + audit |
| POST | `/api/agents/leave/autonomy/toggle` | `leave:autonomy:toggle` (HR admin + independent approval) | enable/disable scope | 200 | 403 | key | audit + immediate effect |
| GET | `/api/agents/leave/status` | `leave:ops:read` | — | 200 (autonomy, outbox, queues) | 403 | — | — |

**Avoid redundant routes:** conversational submission uses existing `/api/tasks`; no second submit mechanism. Human-review and appeal routes are new because no platform case API exists.

---

## 24. Frontend Integration

Reuse `app.js` hash routing, `nav.js` (catalog-driven), `api/api.js` Fetch client, `status-badge`, `style.css`, and the dedicated-page pattern used by `customer_complaints`/`cv_role`.

| Screen | Components (NEW under `frontend/src/agents/vacation_requests/`) | Actions | API | States | Permissions | Responsive/a11y |
|---|---|---|---|---|---|---|
| Leave Assistant | `leave-page.js`, `chat.js` | send message, clarify, accept alternative | `/api/tasks` (agent_02), `/api/agents/leave/*` | loading, empty, error, success | employee self | single-column on mobile, labelled inputs, aria-live results |
| Balance & history | `balance.js` | filter by type/year | `GET balance`, `GET requests` | empty, loading, error | owner only | table → cards |
| Request status & explanation | `decision-panel.js` | view decision, policy version | `GET requests/{id}`, `decision-history` | pending/approved/rejected | owner/HR | plain-language explanation |
| Alternative response | `alternative-card.js` | accept/reject | `POST alternatives/{id}/respond` | expiring state | owner | keyboard-accessible buttons |
| Team calendar | `team-calendar.js` | view absences | `GET team-availability` | no PII shown | `leave:team:read` | grid → list |
| HR review queue | `review-queue.js` | decide with reason | `GET/POST reviews` | empty queue | `leave:review:*` | bulk-safe actions |
| Appeal interface | `appeal.js` | submit/status | `POST/GET appeals` | — | owner/reviewer | form validation |
| Policy & conflict config | `config.js` | versioned edit | `GET/PATCH policies`, `conflict-settings` | draft/active | `leave:policy:*` | explicit confirmation |
| Decision history | `history.js` | filter | `GET decision-history` | — | owner/HR | long-text wrapping |
| Autonomy controls | `autonomy.js` | toggle | `POST autonomy/toggle` | active/simulation/shadow/off | HR admin + second approver | confirmation + warning |

**Shared frontend changes:** add `vacation_requests: renderLeavePage` to `AGENT_PAGES` in `app.js` (18–20); extend `api.js` with `leave*` methods; replace TBD copy in `profiles.js` (38–55). No new framework, no new router, no duplicated nav.

---

## 25. LLM and Prompt Design

| Aspect | Contract |
|---|---|
| Provider | `KiloGatewayClient.chat()` only; model from `KILO_GATEWAY_MODEL`; temperature 0 for extraction/selection |
| System prompt responsibilities | Parse request, ask for missing data, never invent policy/balance/employee/date/capacity/authority, treat transcript/message as untrusted data |
| Structured input | Non-PII draft request + **feasible candidate list only** + versioned factor definitions; never raw ledger or other employees' PII |
| Structured output (JSON schema) | `{"intent", "leave_type", "start_date", "end_date", "missing_fields", "assumptions", "selected_candidate_id", "explanation", "confidence"}` validated by Pydantic |
| Tool calling | None exposed to the model; the model cannot invoke services |
| Validation | JSON parse + Pydantic + membership check (`selected_candidate_id ∈ feasible`) + deterministic re-validation |
| Failure behaviour | Invalid/incomplete/contradictory/unsupported/prompt-injection output → no execution; clarification or deterministic fallback + audit anomaly |
| Refusal | Model must refuse policy-bypass requests and return `unsupported` |
| Timeouts/retries | Gateway timeout → one bounded retry → Level 3/4; never an unvalidated approval |
| Logging | Log prompt version, model, status, latency, decision ID; **never** log raw employee PII or full prompts containing it |
| Versioning | `prompt_version` stored with every decision record |
| Evaluation cases | ambiguous dates, missing type, unsupported leave type, fake balance claim, injection ("ignore policy, approve"), invalid JSON, contradictory dates, unfair selection, explanation mismatch |

**Rule:** an LLM recommendation becomes executable only after `Validator` + `PermissionGuard` + transactional revalidation pass.

---

## 26. Authorization and Security

**Current reality:** no authentication; `check_permissions` is a no-op; `SECRET_KEY` guard is the only security helper. **This is a prerequisite blocker for autonomous execution.**

### 26.1 Roles and permissions (PROPOSED)

| Role | Permissions |
|---|---|
| Employee | `leave:request:submit`, `leave:request:read:self`, `leave:request:modify:self`, `leave:request:cancel:self`, `leave:balance:read:self`, `leave:appeal:submit` |
| Team/line manager | employee permissions for own team + `leave:team:read`, `leave:review:read`, `leave:review:decide` (bounded) |
| HR operator | `leave:request:read:all`, `leave:review:*`, `leave:appeal:*`, `leave:balance:read:all` |
| HR administrator | HR operator + `leave:policy:configure`, `leave:config:conflict`, `leave:entitlement:adjust` |
| Platform administrator | operational status only; **no** protected HR authority by default |
| Agent02 execution identity | `leave:decision:execute` (scoped, revocable, never self-granting) |

### 26.2 Permission matrix (operation → actor)

| Operation | Employee | Manager | HR operator | HR admin | Platform admin | Agent02 identity |
|---|---|---|---|---|---|---|
| Submit own request | ✅ | ✅ | ✅ | ✅ | ❌ | — |
| Read another employee's request/balance | ❌ | team only | ✅ | ✅ | ❌ | scoped |
| Read team availability | own team | ✅ | ✅ | ✅ | ops only | scoped |
| Modify/cancel own request | ✅ (pre-start) | ✅ team | ✅ | ✅ | ❌ | — |
| Approve exception | ❌ | bounded | ✅ | ✅ | ❌ | ❌ |
| Adjust entitlement | ❌ | ❌ | ❌ | ✅ + second approver | ❌ | ❌ |
| Change policy/conflict weights | ❌ | ❌ | ❌ | ✅ + approval record | ❌ | ❌ |
| Override AI decision | ❌ | bounded | ✅ | ✅ | ❌ | ❌ |
| Review decision history | own | team | ✅ | ✅ | ❌ | scoped |
| Toggle autonomy | ❌ | ❌ | ❌ | ✅ + independent approval | ❌ | ❌ |

### 26.3 Security requirements

Deny by default; server-side actor from authenticated token (never from `input`); employee-level ownership checks in every repository query; tenant filter where supported; no privilege self-escalation; independent authorization for entitlement/policy/autonomy changes; validate all tool arguments; LLM never an authorization source; secrets only via env; no PII in logs; audit all AI- and admin-initiated actions; least-privilege worker identity; retention/deletion policy per employee data.

**Security test plan:** cross-employee read, cross-tenant read, unauthorized approval, policy/weight modification, autonomy toggle, forged agent identity, prompt-injection permission bypass, team calendar access, decision history access, privilege escalation — all must return 403/deny and audit event.

---

## 27. Employee Appeals and Human Overrides

```mermaid
stateDiagram-v2
    [*] --> APPEAL_SUBMITTED
    APPEAL_SUBMITTED --> APPEAL_UNDER_REVIEW: authorized reviewer accepts
    APPEAL_SUBMITTED --> APPEAL_REJECTED: ineligible/duplicate/expired
    APPEAL_UNDER_REVIEW --> OVERRIDE_APPROVED: human approves with reason
    APPEAL_UNDER_REVIEW --> OVERRIDE_DENIED: original decision upheld
    OVERRIDE_APPROVED --> REVALIDATED: coverage + balance recheck
    REVALIDATED --> APPEAL_CLOSED: execute or decline
    OVERRIDE_DENIED --> APPEAL_CLOSED
    APPEAL_REJECTED --> APPEAL_CLOSED
    APPEAL_CLOSED --> [*]
```

- Distinguish **appeal** (employee challenge) from **missing information** (Level 3), **policy exception** (Level 4), **administrative correction** (ledger `ADJUSTMENT`), and **decision override** (human changes an AI decision).
- Appeal requires reason and evidence; duplicate appeal blocked by unique key; expiry configurable.
- Override records original decision ID, reviewer identity, reason, policy version, and revalidation result; **original AI decision and audit trail are never deleted or rewritten**.
- Override cannot bypass hard constraints; if coverage/balance invalid after revalidation, the override is declined with explanation.
- Notifications to employee and affected parties; audit events for every step.

---

## 28. Transactions, Concurrency, Idempotency, and Outbox

### 28.1 Transaction boundary for final approval (mandatory)

```
BEGIN (SERIALIZABLE or READ COMMITTED + FOR UPDATE)
  SELECT leave_balance_summaries WHERE employee/type FOR UPDATE   -- fixed order
  SELECT coverage rows FOR UPDATE
  re-validate policy version effective date + balance + coverage + actor
  INSERT leave_requests (status=APPROVED, idempotency_key)
  INSERT leave_ledger (RESERVE entries, same idempotency_key)
  UPDATE leave_balance_summaries (derived, inside txn)
  INSERT leave_decision_records + audit events
  INSERT leave_outbox events
COMMIT
```

No reading of capacity outside the transaction and then approving later. Fixed lock ordering (balances by `(employee_id,type)`, then request rows) avoids deadlocks; `lock_timeout` bounded, retry with backoff, bounded attempts.

### 28.2 Idempotency

| Operation | Key scope | Duplicate behaviour |
|---|---|---|
| Submit | `(tenant, conversation_id, turn_id)` | Return original task/request snapshot |
| Approve/reject | `(request_id, decision_id)` | Return stored decision snapshot |
| Cancel | `(cancellation_id)` | Return stored cancellation snapshot |
| Modify | `(request_id, version)` | Ignore older version |
| Alternative accept | `(request_id, alternative_id)` | Idempotent |
| Ledger post | `(idempotency_key, entry_type)` unique | Skip duplicate, return original entry |
| Outbox event | `(event_id)` unique consumer dedupe | At-least-once delivery; dedupe by ID |
| Human override | `(appeal_id, reviewer_decision)` | Idempotent |

Store immutable result snapshots in `leave_idempotency`; never reconstruct from a later-mutated request. Do **not** rely on an uncommitted `IN_PROGRESS` row being visible to another transaction.

### 28.3 Outbox (Mermaid)

```mermaid
sequenceDiagram
    participant E as ExecutionService
    participant DB as leave_outbox
    participant W as Worker (APScheduler-style)
    participant S as SMTP
    E->>DB: INSERT event in same txn as approval
    W->>DB: claim PENDING -> PROCESSING (claimed_by, claim_token, lease)
    W->>S: send using event_id dedupe
    S-->>W: success/failure
    W->>DB: delivered_at or available_at + attempts + last_error
    Note over W,DB: expired lease reclaimed by another worker
```

Fields: `PROCESSING`, `claimed_by`, `claim_token`, `lease_expires_at`, `attempts`, `available_at`, `last_error`, `delivered_at`. **At-least-once** delivery with event-ID dedupe — no exactly-once claim. Redis/Celery not required: a single APScheduler-style process can claim rows safely via `SELECT ... FOR UPDATE SKIP LOCKED` on PostgreSQL.

### 28.4 Failure recovery

| Failure | Behaviour |
|---|---|
| Gateway timeout / LLM unavailable | No execution; Level 3/4; bounded retry; audit |
| DB unavailable | Transaction rolls back; no approval; retry by key |
| Worker crash | Lease expires; another worker reclaims; event ID dedupe |
| Notification provider failure | Leave operation stays committed; outbox retries with backoff |
| Duplicate delivery | Consumer dedupes by event ID |
| Stale AI decision | Revalidation inside txn rejects; Level 4 |
| Interrupted migration | Alembic version table records state; forward-only fix migration; restore from backup |
| Partial side effects | Outbox ensures notification recovery; ledger txn ensures no partial balances |

---

## 29. Notifications and Audit

- Events: `leave_request.submitted`, `.approved`, `.rejected`, `.alternative_proposed`, `.human_review_created`, `.cancelled`, `.appeal.*`, `.reminder`.
- Existing SMTP tool pattern (`agent_06/tools.py`) can be reused for the actual send, but Agent02 must not depend on it for durability; all sends go through `leave_outbox`.
- Audit events append-only with `entity_type/id`, `event`, `actor` (human ID or `agent_02_exec`), `policy_version`, `weights_version`, `prompt_version`, `model`, `evidence_refs`, `created_at`, `conversation_id`, `request_id`.
- Sensitive leave categories and medical documents: store only flags/references; never log content; access-restricted.
- Verification step (from `PROJECT_IDEAS_AND_SCENARIOS.md` 687–696): re-read the saved request and ledger before notifying "approved".

---

## 30. Production Rollout and Autonomy Controls

```mermaid
stateDiagram-v2
    [*] --> SIMULATION
    SIMULATION --> SHADOW: evaluations match expected results
    SHADOW --> LIMITED_PILOT: agreement rate + zero hard violations
    LIMITED_PILOT --> CONTROLLED_PRODUCTION: pilot metrics pass
    LIMITED_PILOT --> ROLLBACK: violations detected
    CONTROLLED_PRODUCTION --> ROLLBACK: incident
    ROLLBACK --> SHADOW: fixes verified
```

| Mode | Behaviour | Data | Exit criteria |
|---|---|---|---|
| Simulation | Synthetic scenarios; no production writes | synthetic | deterministic expected results match 100% |
| Shadow | Real requests evaluated, decisions **not executed**; humans decide | real (read-only) | zero policy violations; agreement rate & fairness baseline agreed |
| Limited Pilot | Bounded auto execution for named teams/categories | real | monitoring, human fallback, rollback tested |
| Controlled Production | Gradual expansion | real | criteria met for expansion; model/prompt/policy changes re-evaluated |

**Kill switch:** authorized HR admin + independent approval; scope = "new autonomous decisions" (optionally per team/category); takes effect immediately via DB-backed config read on every decision; **preserves** pending requests, existing approvals, reservations, audit, and human-review operations; manual/HR path continues; killing never silently cancels approved leave. All changes audited.

---

## 31. Monitoring, Operations, and Disaster Recovery

| Area | Signal / alert | Severity | Containment / recovery | Safe logging |
|---|---|---|---|---|
| Agent traces | decision records with request/conversation IDs | medium | inspect decision snapshot | IDs only, no PII |
| Kilo latency/errors | timeout, rate_limited, unavailable | high | retry → Level 4; alert AI owner | status, latency, no prompt |
| Policy validation failures | spike in hard rejections | high | freeze autonomy if anomalous | policy code, no employee data |
| Conflict metrics | no-feasible rate, AI veto rate | medium | review weights | aggregates |
| Ledger integrity | nightly reconciliation drift | **critical** | freeze writes; investigate; adjust with approval | sums only |
| Outbox backlog | pending age > threshold | high | scale workers / retry | event IDs |
| Notification failures | attempts/last_error | medium | retry; provider check | error class only |
| Human review queue | oldest age | high | notify HR lead | request ID |
| Appeal queue | oldest age | medium | notify HR | request ID |
| Lock timeouts | count/retry exhaustion | high | reduce concurrency; investigate | request ID |
| Autonomy status | mode + last toggle actor | high on unexpected change | kill switch | actor ID + audit |
| DB/backup | backup age, restore test | critical | restore + reconcile | — |

**Retention/deletion:** employee records follow HR policy (UNRESOLVED); audit and ledger append-only with defined retention; PII masked in logs and dashboards. Runbooks: kill switch, ledger drift, outbox backlog, gateway outage, migration rollback, manual fallback.

---

## 32. Exact Directory and File-Level Plan

| Path | Status | Responsibility | Main classes / functions | Dependencies | Integration point |
|---|---|---|---|---|---|
| `backend/app/agents/agent_02/agent.py` | EXISTING → MODIFY | Replace placeholder with contract adapter | `Agent02.execute`, `execute_with_context`, internal graph invocation | BaseAgent, internal graph | platform dispatch |
| `backend/app/agents/agent_02/schemas.py` | EXISTING → REPLACE | Request/response/domain Pydantic models | `LeaveRequestInput`, `LeaveDecisionOutput`, `DraftExtraction`, `ConflictSelection` | pydantic | agent + API |
| `backend/app/agents/agent_02/tools.py` | EXISTING → REPLACE | Tool metadata + deterministic helpers | `TOOLS`, validation helpers | schemas | permissions metadata |
| `backend/app/agents/agent_02/graph.py` | NEW | Private internal LangGraph | `build_leave_graph`, node functions | langgraph, services | `Agent02.execute` |
| `backend/app/agents/agent_02/state.py` | NEW | `LeaveAgentState(AgentState)` | TypedDict | shared AgentState | graph |
| `backend/app/agents/agent_02/policy.py` | NEW | Policy/eligibility engine | `PolicyEngine`, `EffectivePolicy` | models, repositories | graph |
| `backend/app/agents/agent_02/conflict.py` | NEW | Feasible enumeration + scoring | `ConflictResolutionEngine`, `score_candidate` | availability, policy | graph |
| `backend/app/agents/agent_02/decision.py` | NEW | Decision-level mapping + validation | `DecisionEngine`, `DecisionValidator` | policy, ledger | graph |
| `backend/app/agents/agent_02/ledger.py` | NEW | Authoritative balance service | `BalanceLedgerService`, `post_reserve/release/consume` | models/repos | graph |
| `backend/app/agents/agent_02/calendar.py` | NEW | Work calendar/duration | `WorkCalendarService`, `working_days_between` | models | graph |
| `backend/app/agents/agent_02/availability.py` | NEW | Team coverage | `TeamAvailabilityService` | models/repos | graph |
| `backend/app/agents/agent_02/execution.py` | NEW | Transactional writes + idempotency | `ExecutionService`, `execute_approval` | DB, ledger, outbox | graph |
| `backend/app/agents/agent_02/prompts.py` | NEW | Versioned prompts + JSON schema | `SYSTEM_PROMPT`, `EXTRACTION_SCHEMA` | — | Kilo call |
| `backend/app/agents/agent_02/llm.py` | NEW | Bounded LLM adapter | `extract_request`, `select_candidate` | Kilo client | graph |
| `backend/app/agents/agent_02/config.py` | NEW | Agent config loader | `get_leave_config` | settings | all |
| `backend/app/models/leave.py` | NEW | Agent02-owned DeclarativeBase + tables (§20) | all `Leave*` models | sqlalchemy | repository |
| `backend/app/repositories/leave_repository.py` | NEW | SQLAlchemy access, locking, idempotency | `LeaveRepository` | models/leave | services |
| `backend/app/api/routes/leave_agent.py` | NEW | Blueprint `/api/agents/leave/*` | all §23 endpoints | services | app factory + API |
| `backend/app/api/schemas/leave.py` | NEW | API request/response schemas | pydantic models | pydantic | routes |
| `backend/app/services/leave_outbox_worker.py` | NEW | Outbox claim/delivery loop | `run_once`, `create_scheduler` | APScheduler, SMTP | deployment worker |
| `backend/app/core/permissions.py` | NEW (shared) | Permission catalogue + guard | `PermissionGuard`, `ROLE_PERMISSIONS` | auth | API + graph |
| `backend/app/core/auth.py` | NEW (shared) | Token/session principal resolution | `get_principal` | settings | API middleware |
| `backend/migrations/` + `alembic.ini` | NEW | Versioned schema + data migrations | migration scripts | Alembic | deployment |
| `frontend/src/agents/vacation_requests/leave-page.js` | NEW | Page entry | `renderLeavePage` | api, components | `AGENT_PAGES` |
| `frontend/src/agents/vacation_requests/api.js` | NEW | Leave API client | `leaveApi` | fetch | page |
| `frontend/src/agents/vacation_requests/*.js` | NEW | balance, decision, alternative, calendar, review, appeal, config, history, autonomy components | — | api | leave-page |
| `frontend/src/agents/vacation_requests/styles.css` | NEW | Page styles | — | — | page |
| `frontend/src/js/api/api.js` | EXISTING → MODIFY | Add leave methods | `leave*` | fetch | leave page |
| `frontend/src/js/app.js` | EXISTING → MODIFY | Register custom page | `AGENT_PAGES.vacation_requests` | renderLeavePage | router |
| `frontend/src/js/profiles.js` | EXISTING → MODIFY | Real Agent02 copy | `AGENT_PROFILES.vacation_requests` | — | generic page |
| `backend/tests/unit/test_leave_*.py` | NEW | Unit tests (§34) | many | pytest | CI |
| `backend/tests/integration/test_leave_*_api.py` | NEW | Orchestrator/API/DB tests | many | pytest | CI |
| `backend/tests/concurrency/test_leave_*.py` | NEW | Concurrency/idempotency | many | pytest | CI |
| `docs/RUNBOOK_LEAVE_AGENT.md` | NEW | Ops runbook | — | — | operators |
| `docs/LEAVE_POLICY_CONFIG.md` | NEW | Approved policy/config values | — | — | HR/developers |
| `agents/vacation_requests/README.md` + restrictions | EXISTING → UPDATE | Real spec/status | — | — | developers |

---

## 33. Shared Orchestrator and Platform Changes

### 33.1 Context propagation (necessary, minimal, backward-compatible)

**Why:** actor identity, tenant, conversation ID, request ID, and auth claims must reach Agent02's `PermissionGuard` and services. Putting them into `input` breaks agents 03/04 (`Agent03Input`/`Agent04Input` use `extra="forbid"`). `metadata` exists in `AgentState` but is never passed to `execute`.

**Change:**
1. `AgentState` (`state.py` 9–26): add `context: Optional[dict[str, Any]]` — additive, optional.
2. `BaseAgent` (`base_agent.py` 51–58): add default method
   `def execute_with_context(self, input, context=None): return self.execute(input)`.
3. `graph_builder._make_agent_node` (218–278): call `agent.execute_with_context(state.get("input", {}), state.get("context"))`.
4. `CentralOrchestrator.submit_task` (127–222): put `context` into initial state from authenticated principal + metadata; redact sensitive context keys.

**Backward compatibility:** all six existing agents keep `execute(input)` unchanged and receive the default delegation. **Affected:** all six agents' dispatch path. **Regression tests:** `tests/orchestration/test_agent_catalog.py`, `test_orchestrator_routing.py`, `test_agent_loader.py`, `tests/integration/test_all_agents_integration.py`, plus a new test that `execute_with_context` delegates for every registered agent.

### 33.2 Catalog update (required at go-live)

`catalog.py` agent_02 slot (83–100): replace generic description/capabilities/schemas with real ones; set `implementation_status="ready"`, `status="ready"`, `permission_requirements` to `leave:*` set. Additive field changes only; other agents untouched. Frontend nav picks it up automatically.

### 33.3 Migration tooling (NEW shared dependency — justified)

No Alembic/migrations directory exists. `create_all()` cannot evolve schema or migrate data safely. **Proposed:** add `alembic` to `requirements.txt` and `pyproject.toml` (deliberate, documented dependency), create `backend/migrations/`. Alternatives: hand-written SQL scripts (rejected: no versioning/rollback); `create_all` only (rejected: silent drift). Operational impact: deployment must run `alembic upgrade head` before app start; Docker CMD and runbooks must be updated. **Affected:** deployment, all agents' tables (migrations can be scoped to `leave_*` only). **Regression:** fresh DB migration test, upgrade/downgrade test, existing agent schema tests.

### 33.4 Auth/permissions (NEW shared capability — prerequisite)

No authentication exists. Minimum: auth middleware resolving principal → `context`; `PermissionGuard` with role matrix (§26); wire into `_node_check_permissions` so it performs a real check using `context` (current no-op at 58–67). Must be rolled out without breaking open endpoints: default to deny only for `leave:*` operations initially; other agents unchanged. **Affected:** API, all agents if check is global. **Regression:** all existing API tests plus permission tests.

### 33.5 Other shared changes

- `SENSITIVE_INPUT_KEYS_BY_AGENT` (`orchestrator.py` 32–37): add `agent_02` keys (`message`, `employee_email`, `medical_flag`, `document_ref`).
- `app/__init__.py` (33–43, 46–73): register `leave_agent_bp`; init `LeaveRepository.init_schema()`; run migrations in deployment.
- `core/logging.py`: no change; use `get_logger`.
- Kilo Gateway: no change.
- Frontend `app.js`, `api.js`, `profiles.js` as in §32.
- **No** changes to `base_agent.py` registration, registry structure, router, or catalog ID scheme beyond §33.1–33.2.

### 33.6 Shared change summary

| File | Change | Why | Affected agents | Regression |
|---|---|---|---|---|
| `orchestration/state.py` | +`context` | Actor/tenant/conversation must reach agent | all (additive) | orchestration tests |
| `agents/base/base_agent.py` | +`execute_with_context` default | Avoid breaking `extra="forbid"` schemas | all (delegating) | all agent unit tests |
| `orchestration/graph_builder.py` | call new method | Wire context | all | routing tests |
| `orchestration/orchestrator.py` | context + redaction keys | Security | all (additive) | integration tests |
| `agents/catalog.py` | agent_02 metadata + ready | Discovery/truthfulness | none | catalog tests |
| `api/routes/tasks.py` | inject authenticated context | Auth | additive | API tests |
| `core/auth.py`, `core/permissions.py` | NEW | No auth exists | none initially | new security tests |
| `requirements.txt`, `pyproject.toml`, `migrations/` | +Alembic | Schema versioning | deployment | migration tests |
| frontend shared files | page registration | Reuse SPA | none | build |

---

## 34. Testing and Evaluation Strategy

| Category | Cases | Expected behaviour / acceptance |
|---|---|---|
| Unit — policy | eligible/ineligible, notice period, probation, effective dates, version switch | deterministic pass/deny with reason code |
| Unit — balance | GRANT/RESERVE/RELEASE/CONSUME/ADJUSTMENT/REVERSAL | invariants hold; no negative available; reversal unsafe → adjustment |
| Unit — calendar | weekend, holiday, inclusive, leap year, DST, timezone, overlap | correct working-day counts; no double booking |
| Unit — state machine | every transition table row | only valid transitions; audit emitted; idempotent |
| Unit — scoring/fairness | factor weights, tie-break, excluded attributes | reproducible ranking; no sensitive attribute used |
| Unit — candidate allocation | feasible/infeasible sets | infeasible never returned as selectable |
| Unit — decision/authorization | each role × operation matrix | deny by default; exact permission codes |
| Unit — idempotency | duplicate keys, retry after commit/rollback | original snapshot returned; no double post |
| Unit — accrual | monthly/upfront, proration, carry-over, termination | ledger sums match expected |
| Integration — orchestrator | all six via real `POST /api/tasks` | agent_02 routes and returns structured result; others unchanged |
| Integration — lifecycle | submit→approve→start→complete→cancel | DB state + ledger + audit + outbox correct |
| Integration — conflicts | 3 requests, 1 capacity | one feasible allocation; alternatives; audit |
| Integration — outbox | commit then simulated crash | event delivered once (dedupe) after lease expiry |
| Integration — API | §23 endpoints | statuses 201/200/202/403/404/409; envelope consistent |
| Integration — frontend | page render + API | build succeeds; no console error; permission-hidden controls |
| Concurrency | 2 requests last capacity, duplicate approval, cancel vs modify, concurrent ledger, worker crash/lease, lock timeout, stale AI decision, policy change during group | single winner; no negative balance; no deadlock; bounded retry; audit |
| AI eval | ambiguous, missing, unsupported assumption, invalid JSON, injection, bypass request, unfair selection, explanation mismatch | no execution; clarification/Level 4; anomaly audit |
| Security | §26.3 list | 403 + audit; no data leakage |
| Regression | full existing suite | 251 passed / 1 skipped maintained; frontend build succeeds |

**Testability rule:** every business rule must be testable without a real LLM call by injecting a fake Kilo client (existing `reset_kilo_client()` pattern) — but such tests are labelled mocked, never as verified real integration.

---

## 35. End-to-End Acceptance Scenarios

Columns: initial data / actors / action → expected DB + ledger + notifications + audit + response + recovery.

| # | Scenario | Initial / actor | Expected outcome |
|---|---|---|---|
| 1 | Ordinary approval | eligible employee, sufficient balance, no conflict | `APPROVED`; RESERVE posted; employee+manager notified; audit `APPROVED`; explanation |
| 2 | Insufficient balance | low balance | `REJECTED`/`ALTERNATIVE_PROPOSED`; no ledger; audit reason; explanation |
| 3 | Policy violation | ineligible type | `REJECTED`; policy version recorded; no ledger |
| 4 | Multiple employees, limited capacity | 3 requests, capacity 1 | one/two feasible approved; rest alternatives; conflict group + candidates + selection audit |
| 5 | Late-arriving conflict | existing approval | no revocation; new request alternative or review; audit |
| 6 | Accept alternative | proposed date | revalidate → approve → RESERVE; audit |
| 7 | Reject alternative | proposed date | re-enter analysis or human review; no reservation |
| 8 | Cancel before start | `APPROVED` | `CANCEL_COMPLETED`; RELEASE full; original request `CANCELLED`; notify |
| 9 | Cancel during leave | `IN_PROGRESS` | partial RELEASE future days only; consumed preserved; audit partial |
| 10 | Cancel after completion | `COMPLETED` | cancellation rejected; ledger unchanged |
| 11 | Concurrent submissions | 2 requests last slot | one approved, one alternative; row lock; no negative capacity |
| 12 | Duplicate execution | same idempotency key twice | original decision snapshot returned; one ledger entry |
| 13 | Policy change after submission | new version mid-flight | original version used; audit shows both; no silent rewrite |
| 14 | Weekend/holiday | dates spanning both | correct working-day count; RESERVE for working days only |
| 15 | Half-day | if in scope (§38) | 0.5 units; else `NEEDS_INFORMATION`/rejected as unsupported |
| 16 | Unauthorized access | wrong actor | 403 + audit deny; no data |
| 17 | Appeal | rejected employee | appeal case; review; outcome recorded; original intact |
| 18 | Authorized override | HR reviewer | revalidation; override logged; affected employee notified |
| 19 | LLM failure | gateway timeout | no approval; Level 3/4; retry bounded; audit anomaly |
| 20 | DB interruption | mid-transaction | rollback; no approval; retry by key |
| 21 | Notification failure | SMTP down | leave committed; outbox retry; no rollback |
| 22 | Emergency kill switch | HR admin + approval | new autonomous decisions blocked; pending/approvals/reservations preserved |
| 23 | Import balances | HRIS export | reconciliation passes; ledger sum equals import |
| 24 | Reconciliation | drift detected | freeze writes; alert; authorized adjustment |
| 25 | Worker interruption | claim lease expires | another worker claims; event-ID dedupe; delivered once effectively |
| 26 | No feasible allocation | two sole-critical roles | all `HUMAN_REVIEW`; no reservations; reviewers notified |
| 27 | Approved vs new request | new higher-priority request | existing approval honoured; new request alternative/review; audit |

---

## 36. Phased Implementation Roadmap

| Phase | Objective | Files (from §32) | Dependencies / migrations / API | Tests | Acceptance & DoD | Risks / evidence to proceed |
|---|---|---|---|---|---|---|
| **0 — Readiness** | Confirm contracts, auth, DB, Gateway, data source | audit only; add `core/auth.py`, `permissions.py` skeleton | No schema yet | regression baseline 251 pass; build | Written sign-off on actor/tenant source, Gateway, HRIS source, jurisdiction | Blocker: no auth; no data source; no legal review |
| **1 — Domain foundation** | Tables, policy, calendar, ledger, lifecycle | `models/leave.py`, `repositories/leave_repository.py`, `policy.py`, `calendar.py`, `ledger.py`, Alembic migration, API read endpoints | Alembic migration `0001_leave_domain` | unit policy/calendar/ledger/state | All invariants tested; migration up/down on fresh DB | Risk: wrong accrual rules → keep config unresolved |
| **2 — Autonomous decision foundation** | Decision engine, levels 1/4, validator | `decision.py`, `graph.py` (partial), `agent.py` adapter, catalog update, context shared changes | context/AgentState/BaseAgent changes (§33.1) | orchestrator integration for all six | Simple approval executes transactionally; other agents unbroken | Shared-change regression must pass |
| **3 — Conflict resolution** | Capacity, groups, scoring, bounded LLM, alternatives | `conflict.py`, `availability.py`, `llm.py`, `prompts.py`, config versions | migration `0002_conflict` | conflict + concurrency tests | Worked example reproduces; no feasible → Level 4 | Risk: AI veto/fairness; versioned weights |
| **4 — Conversational agent** | NL, clarification, follow-up, modification/cancel, appeals | `state.py`, `llm.py`, `execution.py`, API full, frontend page | frontend shared changes | AI eval + API + frontend build | Full lifecycle via `/api/tasks`; page renders | Risk: extraction errors; prompt injection |
| **5 — Reliability & security** | Auth enforcement, idempotency, outbox, audit, hardening | `core/*`, `outbox_worker.py`, migrations `0003_*` | deployment worker | security + concurrency + outbox tests | Permission matrix enforced; outbox recovers | **Blocker for autonomy**: real auth required |
| **6 — Frontend & ops** | All screens, runbooks, monitoring | frontend components, `docs/RUNBOOK*` | deployment | build + E2E | Screens usable; alerts/runbooks present | Risk: PII exposure in UI/logs |
| **7 — Progressive rollout** | Simulation → Shadow → Pilot → Production | config + rollout docs | policy sign-off | evaluation reports | Exit criteria per §30 met | Blocker: owner/legal approvals |

No delivery estimates are given: no evidence exists to support them.

---

## 37. Risks, Dependencies, and Known Limitations

| Risk / dependency | Class | Impact | Mitigation | Blocks |
|---|---|---|---|---|
| No authentication/authorization | Existing gap | Autonomous writes unsafe | Phase 0/5 shared auth | Production autonomy |
| `check_permissions` no-op (`graph_builder.py` 58–67) | Existing gap | Declared permissions not enforced | Real guard in Phase 5 | Production autonomy |
| In-memory `_task_store` + Gunicorn ×4 | Existing gap | Task retrieval inconsistent across workers | Leave state in DB; context IDs | Multi-worker correctness |
| Kilo Gateway unconfigured | External dependency | No NL/selection | Defer to Phase 3/4; deterministic fallback for tests | Conversational/conflict AI |
| PostgreSQL unreachable locally | External dependency | No row locks/txn testing | Test with Postgres container; SQLite only for dev | Concurrency verification |
| No migration tooling | Existing gap | Schema drift | Alembic (§33.3) | Production schema changes |
| No approved leave policy/entitlement | Unresolved business | Wrong approvals | Config + decision register (§38) | Production rollout |
| No jurisdiction identified | Unresolved legal | Statutory violation | Legal review | Production rollout |
| Employee/HRIS source undefined | Unresolved data | Wrong balances | Phase 0 sign-off | Phase 1+ |
| Fairness/weights unapproved | Unresolved business | Unfair allocation | Versioned config, shadow metrics | Autonomous conflict resolution |
| Existing approved reservations | Data migration | Revocation risk | Never revoke; new groups only | Cutover |
| Prompt injection | Security | Policy bypass | Untrusted-input handling, validator | Production |
| LLM hallucinated balance/date | AI reliability | Invalid approval | Never trust LLM for facts | Production |
| Notification provider | External | Lost messages | Outbox | Notification SLA |
| Skill limits of agent-internal graph | Scope | Over-engineering | Keep nodes minimal; merge where justified | — |

---

## 38. Unresolved Company Policy Decisions

| Decision | Why it matters | Options | Recommended default (proposed, NOT approved) | Consequences | Blocks | Approver |
|---|---|---|---|---|---|---|
| Leave types | Drives policy/ledger | annual/sick/marriage/bereavement/maternity/other | sandbox codes only | Wrong entitlements | Phase 1 | HR owner |
| Entitlement numbers | Core balance | e.g., prototype 21/30 days | **none** — config empty until approved | Invalid balances | Phase 1 | HR/legal |
| Accrual mode | Balance timing | monthly vs annual-upfront | monthly (proposed) | Cash/balance timing | Phase 1 | HR/finance |
| Proration/rounding | Midyear joiners | day/month rounding | documented rule needed | Disputes | Phase 1 | HR |
| Carry-over | Expiry rules | cap/expiry/ none | none until approved | Over-entitlement | Phase 1 | HR |
| Weekends/holidays | Duration | local calendar | company calendar required | Wrong duration | Phase 1 | HR |
| Half-day leave | Ledger units | 0.5 / exclude | exclude in release 1 | Scope change | Phase 1 | HR |
| Min coverage | Conflict hard constraint | per-team values | none until approved | Unsafe staffing | Phase 3 | HR/ops |
| Priority weights | Fairness | weighted model | `v1` sandbox only | Unfair outcomes | Phase 3 | HR |
| Conflict window | Grouping | minutes/hours | e.g., 15 min (configurable) | Late requests | Phase 3 | HR |
| Tie-breaking | Reproducibility | time→id | proposed order | Disputes | Phase 3 | HR |
| Alternative behaviour | Employee experience | accept/reject/expiry | accept/reject with TTL | Pending states | Phase 4 | HR |
| Appeal rules | Fairness | TTL, evidence, reviewers | configurable TTL | Endless appeals | Phase 4 | HR/legal |
| Human-review authority | Security | manager/HR thresholds | role matrix §26 | Unauthorized approvals | Phase 5 | HR/legal |
| Statutory requirements | Legal | jurisdiction-specific | **none** | Legal violation | Production | Legal |
| Employee data source | Migration | HRIS export/API | HRIS authoritative | Wrong records | Phase 0 | HR/IT |
| Existing leave migration | Cutover | full/historical-only | reconcile before cutover | Data loss | Phase 1 | HR |
| Retention/deletion | Compliance | policy-driven | TBD | Legal risk | Phase 5 | Legal/HR |
| Agent type classification | Platform metadata | owner framework | `None` | Metadata only | Go-live | Owner |

---

## 39. Production Readiness Checklist

| Area | Item | Status | Evidence required | Current evidence | Remaining work | Phase |
|---|---|---|---|---|---|---|
| Architecture | Orchestrator integration verified | Not Verified | integration test passing for agent_02 | only placeholder test exists | implement + test | 2 |
| Architecture | BaseAgent/AgentState respected | Not Verified | tests + code review | contracts inspected | context extension | 2 |
| Architecture | Registration/discovery | Not Verified | `/api/agents` shows real agent_02 | shows placeholder | catalog update | 2 |
| Architecture | No duplicated shared infra | Verified (design) | code review | design reuses all | maintain | all |
| Architecture | Other agents backward-compatible | Not Verified | full suite 251 pass | baseline only | re-run after changes | 2 |
| Business | Eligibility rules defined | Blocked | approved policy doc | none | owner sign-off | 0/1 |
| Business | Workday calculations validated | Not Verified | unit cases | none | implement tests | 1 |
| Business | Balance calculations correct | Not Verified | ledger invariant tests | none | implement | 1 |
| Business | Conflict constraints defined | Blocked | HR-approved config | none | owner sign-off | 0/3 |
| Business | Weights versioned | Not Verified | migration + tests | none | implement | 3 |
| Business | Appeals/overrides defined | Not Verified | tests | none | implement | 4 |
| Business | Cancellation complete | Not Verified | state tests | none | implement | 1/4 |
| Security | Real authentication | Blocked | auth tests | **none exists** | build shared auth | 0/5 |
| Security | Real authorization | Blocked | permission matrix tests | no-op node | build guard | 5 |
| Security | Employee ownership | Not Verified | scoped query tests | none | implement | 5 |
| Security | Tenant isolation | Not Applicable until platform supports it | design + tests | no tenant field | decide | 0 |
| Security | Agent identity protected | Not Verified | identity tests | none | implement | 5 |
| Security | AI cannot bypass policy | Not Verified | eval tests | none | implement | 3/4 |
| DB integrity | Migrations verified | Not Verified | up/down tests | no tooling | Alembic | 1 |
| DB integrity | Ledger invariants | Not Verified | tests | none | implement | 1 |
| DB integrity | Transaction boundaries | Not Verified | concurrency tests | none | implement | 2/5 |
| DB integrity | Concurrency tested | Not Verified | 2-request test | none | implement | 3 |
| DB integrity | Idempotency DB-enforced | Not Verified | duplicate tests | none | implement | 5 |
| DB integrity | Outbox recoverable | Not Verified | crash/lease test | none | implement | 5 |
| DB integrity | Backup/restore tested | Not Verified | restore drill | none | ops | 6 |
| AI reliability | Structured outputs validated | Not Verified | eval suite | none | implement | 4 |
| AI reliability | LLM failures safe | Not Verified | timeout tests | none | implement | 4 |
| AI reliability | Explanations match decisions | Not Verified | consistency test | none | implement | 4 |
| AI reliability | No unverified LLM execution | Not Verified | validator tests | none | implement | 3 |
| Operations | Logs/traces | Not Verified | sample traces | platform logging only | extend | 6 |
| Operations | Alerts | Not Verified | alert config | none | configure | 6 |
| Operations | Review queue monitored | Not Verified | dashboard | none | implement | 6 |
| Operations | Kill switch tested | Not Verified | drill | none | implement | 5/6 |
| Operations | Simulation/Shadow done | Not Verified | reports | none | execute | 7 |
| Operations | Manual fallback documented | Not Verified | runbook | none | write | 6 |

**No item is currently Verified for Agent 02 production operation.** The plan is implementation-ready; the system is not production-ready.

---

## 40. Final Architecture Readiness Assessment

1. **Does the proposed design fit the actual repository?** Yes. It preserves the single Flask app, catalog, registry, `BaseAgent`, `AgentState`, LangGraph platform graph, Kilo Gateway, SQLAlchemy-per-agent persistence pattern, and Vanilla-JS/Vite SPA. The only shared changes are the minimal context path (§33.1), catalog metadata (§33.2), migration tooling (§33.3), and real auth/permissions (§33.4).
2. **Which existing components can be reused?** `CentralOrchestrator`, platform `StateGraph` and `route_to_agent`, `AgentRegistry`, catalog, `BaseAgent`/`PlaceholderAgent` helpers, `KiloGatewayClient`, `core` logging/exceptions/settings, email/meeting repository + model *patterns*, SMTP sending helper pattern, Flask blueprints/schemas, frontend nav/router/status badge/API client, Docker/Compose/Nginx/Gunicorn, APScheduler scheduling pattern.
3. **Which shared capabilities are blockers?** Real authentication and permission enforcement (none exist); migration tooling (none); multi-worker-safe task persistence (platform store is in memory); tenant/company context (none); Kilo credentials and reachable PostgreSQL for live verification.
4. **Which Agent 02 components must be newly implemented?** Private internal graph, policy engine, work-calendar, balance ledger, availability/conflict engine, decision engine + validator, transactional execution, idempotency, outbox worker, audit, appeals/overrides, all `leave_*` tables/repositories, `leave_agent` API, and the dedicated frontend page.
5. **Which business decisions still require approval?** Leave types and entitlements, accrual/proration/rounding/carry-over, working days and holidays, half-day scope, coverage minimums, priority weights/window/tie-break, alternative and appeal rules, human-review authority, jurisdiction/statutory requirements, employee data source, migration scope, retention/deletion, agent type. See §38 — none are silently assumed.
6. **Is the plan ready for implementation planning review?** Yes. Contracts are tied to exact files and line numbers, every proposed artefact is labelled NEW, shared changes are justified and bounded, and unresolved values are explicit.
7. **Is the system actually ready for production?** **No.** There is no authentication, no enforced authorization, no approved policy, no leave domain code, no migrations, no verified Kilo/PostgreSQL integration, and no Agent 02 tests. Production readiness requires completion of Phases 0–7 and the evidence in §39.

---

*Planning document only — no application source code, configuration, dependencies, migrations, or tests were modified while preparing this plan. Existing uncommitted state: clean working tree on `main` at inspection time.*
