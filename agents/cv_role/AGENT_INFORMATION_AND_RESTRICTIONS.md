# CV & Role — Agent Information and Restrictions

**Agent ID:** `agent_04` · **Directory:** `agents/cv_role` · **Route:** `/agents/cv_role` · **Display:** CV & Role

## A. Agent Identity
Business name: CV & Role · Directory: `cv_role` · Internal ID: `agent_04` · Route: `/agents/cv_role` · Display: CV & Role · Agent type: **TBD — pending owner framework** · Responsibilities: TBD (do not infer from name) · Prohibited: inventing rules, direct provider calls, competing orchestration, fabricated decisions.

## B. Mandatory Technology Stack Rules
Backend: Python 3.11+, Flask, REST, Pydantic, Pytest. Frontend: HTML5, CSS3, vanilla JS ES6+, Fetch, Vite (build only). AI: Kilo Gateway (exclusive), LangGraph, LangChain. Storage: PostgreSQL, pgvector, Redis when required. Deployment/Quality: Docker, Compose, Nginx, Gunicorn, Ruff, MyPy. No alternative frameworks, no direct provider calls, no duplicated integrations, no hardcoded credentials, env config, no unapproved deps.

## C. Existing Orchestrator Integration Guide (real code)
Identified by `agent_04` (catalog `backend/app/agents/catalog.py`; registry `backend/app/orchestration/agent_registry.py`). ID→directory `agent_04`↔`cv_role` (catalog only). Register by subclassing `BaseAgent` (`agent_id="agent_04"`), auto via `__init_subclass__`; keep catalog synced. Implement `execute`/override `validate_input`. Node `agent_agent_04` calls `BaseAgent.get_registered("agent_04")().execute(state["input"])`. Schemas `agent_04/schemas.py`. State `AgentState` read-only. Result→task record→`GET /api/tasks/{id}`. Errors raise/`report_error`. Logging `app.core.logging`. Permissions via `permission_requirements` (`check_permissions` no-op today). Inter-agent only via orchestrator. Test `POST /api/tasks {"agent_id":"agent_04"}`.

## D. Restrictions
No separate orchestrator; no bypass; no ID changes without approval; no duplicate registration; no shared-contract changes without coordination; no hardcoded secrets; no direct provider calls; no duplicated utilities; no unapproved deps; no editing other agents; no breaking APIs; no mock data for real workflows; no claiming unimplemented features work.

## E. Developer Workflow
README → rulebook → `docs/ARCHITECTURE.md` → BaseAgent/orchestrator → env (`RUN_AND_ENV.md`) → implement in `backend/app/agents/agent_04/` → tests → independent → orchestrator → docs/status → Git (`docs/TEAM_DEVELOPMENT_GUIDE.md`).

## F. Agent-Type Classification
**TBD — pending owner framework.** Do not invent. When supplied, document type, justification, implications, tools, behavior, restrictions, tests.

## Candidate Context
None asserted — the name is not a specification. Await owner input.