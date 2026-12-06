# Email — Agent Information and Restrictions

**Agent ID:** `agent_01` · **Directory:** `agents/email` · **Route:** `/agents/email` · **Display:** Email

## A. Agent Identity
- Business name: Email
- Directory: `email`
- Internal registry ID: `agent_01`
- Frontend route: `/agents/email`
- Display name: Email
- Agent type: **TBD — pending owner agent-type framework**
- **Implementation status: `ready`** (specification supplied 2026-12-06, see `docs/EMAIL_AGENT_REPORT.md`)
- Main responsibilities: summarise incoming email (subject, sender, topic, key points, dates, required action, reply needed); classify priority as CRITICAL/HIGH/MEDIUM/LOW with an explanation and confidence; rank the inbox by priority, then nearest deadline, then recency; persist every analysis.
- Scope boundaries: import and analysis only — the agent never sends, deletes, archives or modifies real email.
- Prohibited: inventing deadlines, actions or senders; direct provider calls; competing orchestration; fabricated results or a fabricated LLM status.

## B. Mandatory Technology Stack Rules
**Backend:** Python 3.11+, Flask, REST, Pydantic, Pytest.
**Frontend:** HTML5, CSS3, vanilla JS ES6+, Fetch, Vite (build only).
**AI:** Kilo Gateway (exclusive), LangGraph (orchestration), LangChain (integrations).
**Storage:** PostgreSQL, pgvector when required, Redis when required.
**Deployment/Quality:** Docker, Docker Compose, Nginx, Gunicorn, Ruff, MyPy.
Rules: no alternative frameworks/languages without owner approval; no direct model-provider calls; all LLM via Kilo Gateway; no duplicated shared integrations; no hardcoded credentials; env-based config; follow existing architecture/versions; no unapproved dependencies.

## C. Existing Orchestrator Integration Guide (real code)
- **Identification:** orchestrator routes by internal ID `agent_01` (catalog: `backend/app/agents/catalog.py`; registry: `backend/app/orchestration/agent_registry.py`).
- **ID→directory:** `agent_01` ↔ `email` (catalog only; directory is not a Python module name).
- **Registration:** subclass `app.agents.base.base_agent.BaseAgent` with `agent_id="agent_01"`; auto-registered via `__init_subclass__`; keep catalog slot synced.
- **Contract:** implement `execute(input: dict) -> dict`; override `validate_input`.
- **Task receipt:** graph node `agent_agent_01` in `backend/app/orchestration/graph_builder.py` calls `BaseAgent.get_registered("agent_01")().execute(state["input"])`.
- **I/O schemas:** `backend/app/agents/agent_01/schemas.py` (Pydantic).
- **Shared state:** `AgentState` (`backend/app/orchestration/state.py`); read-only.
- **Lifecycle:** submitted→validated→check_permissions→prepared→dispatched→completed/failed/pending_configuration.
- **Result reporting:** structured dict → task record → `GET /api/tasks/{id}`.
- **Errors:** raise (node sets `failed`) or `report_error()`.
- **Logging:** `app.core.logging`.
- **Permissions/approvals:** declared via `permission_requirements`; enforced at `check_permissions` (no-op today — required shared-platform change).
- **Inter-agent:** only via orchestrator-approved workflows.
- **Test through orchestrator:** `POST /api/tasks {"agent_id":"agent_01","input":{}}`.

## D. Restrictions
Do not: create a separate orchestrator; bypass the central orchestrator; change internal IDs without approval; register duplicate agents; modify shared contracts without coordination; hardcode secrets; call model providers directly; duplicate shared utilities/schemas; add unapproved dependencies; modify another agent's code without coordination; break existing APIs; use mock data for real workflows; claim unimplemented capabilities work.

## E. Developer Workflow
1. Read `agents/email/README.md`. 2. Read this rulebook. 3. Review shared architecture (`docs/ARCHITECTURE.md`). 4. Understand `BaseAgent` + orchestrator. 5. Configure env (`RUN_AND_ENV.md`). 6. Implement inside `backend/app/agents/agent_01/`. 7. Add tests. 8. Test independently. 9. Test through orchestrator. 10. Update docs/status. 11. Submit via approved Git workflow (`docs/TEAM_DEVELOPMENT_GUIDE.md`).

## F. Agent-Type Classification
**Assigned type: TBD — pending owner framework.** Do not invent.

## G. Implementation Notes (added 2026-12-06)
- Code: `backend/app/agents/agent_01/` (contract in `agent.py`, workflow in `service.py`, Kilo path in `llm.py`, deterministic engine in `analyzer.py`).
- Storage: SQLAlchemy table `email_agent_emails` (prefix keeps it clear of other project tables); SQLite fallback when PostgreSQL is unreachable, reported truthfully by `/api/agents/email/status`.
- Permissions declared: `email:read`, `email:analyze`, `email:store` (enforcement still a platform-level no-op).
- When Kilo Gateway is unavailable the deterministic engine runs and the record is labelled `engine=heuristic` with the reason in `llm_status`. No summary is ever fabricated. When supplied, document type, justification, architectural implications, allowed tools, execution behavior, restrictions, and testing requirements here.

## Candidate Context (illustrative only — NOT an assignment)
Brief "inbound message / email intelligence" family referenced only to aid owner mapping.