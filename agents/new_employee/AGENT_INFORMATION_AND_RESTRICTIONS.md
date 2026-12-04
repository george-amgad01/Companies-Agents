# New Employee — Agent Information and Restrictions

**Agent ID:** `agent_05` · **Directory:** `agents/new_employee` · **Route:** `/agents/new_employee` · **Display:** New Employee

## A. Agent Identity
Business name: New Employee · Directory: `new_employee` · Internal ID: `agent_05` · Route: `/agents/new_employee` · Display: New Employee · Agent type: **TBD — pending owner framework** · Responsibilities: TBD · Prohibited: inventing onboarding/access rules, direct provider calls, competing orchestration, fabricated completion.

## B. Mandatory Technology Stack Rules
Backend: Python 3.11+, Flask, REST, Pydantic, Pytest. Frontend: HTML5, CSS3, vanilla JS ES6+, Fetch, Vite (build only). AI: Kilo Gateway (exclusive), LangGraph, LangChain. Storage: PostgreSQL, pgvector, Redis when required. Deployment/Quality: Docker, Compose, Nginx, Gunicorn, Ruff, MyPy. No alternative frameworks, no direct provider calls, no duplicated integrations, no hardcoded credentials, env config, no unapproved deps.

## C. Existing Orchestrator Integration Guide (real code)
Identified by `agent_05` (catalog `backend/app/agents/catalog.py`; registry `backend/app/orchestration/agent_registry.py`). ID→directory `agent_05`↔`new_employee` (catalog only). Register by subclassing `BaseAgent` (`agent_id="agent_05"`), auto via `__init_subclass__`; keep catalog synced. Implement `execute`/override `validate_input`. Node `agent_agent_05` calls `BaseAgent.get_registered("agent_05")().execute(state["input"])`. Schemas `agent_05/schemas.py`. State `AgentState` read-only. Result→task record→`GET /api/tasks/{id}`. Errors raise/`report_error`. Logging `app.core.logging`. Permissions via `permission_requirements` (`check_permissions` no-op today). Inter-agent only via orchestrator. Test `POST /api/tasks {"agent_id":"agent_05"}`.

## D. Restrictions
No separate orchestrator; no bypass; no ID changes without approval; no duplicate registration; no shared-contract changes without coordination; no hardcoded secrets; no direct provider calls; no duplicated utilities; no unapproved deps; no editing other agents; no breaking APIs; no mock data for real workflows; no claiming unimplemented features work.

## E. Developer Workflow
README → rulebook → `docs/ARCHITECTURE.md` → BaseAgent/orchestrator → env (`RUN_AND_ENV.md`) → implement in `backend/app/agents/agent_05/` → tests → independent → orchestrator → docs/status → Git (`docs/TEAM_DEVELOPMENT_GUIDE.md`).

## F. Agent-Type Classification
**TBD — pending owner framework.** Do not invent. When supplied, document type, justification, implications, tools, behavior, restrictions, tests.

## Candidate Context (illustrative only — NOT an assignment)
Brief "onboarding coordination" family referenced only to aid owner mapping.