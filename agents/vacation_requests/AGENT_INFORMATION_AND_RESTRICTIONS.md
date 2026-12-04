# Vacation Requests — Agent Information and Restrictions

**Agent ID:** `agent_02` · **Directory:** `agents/vacation_requests` · **Route:** `/agents/vacation_requests` · **Display:** Vacation Requests

## A. Agent Identity
Business name: Vacation Requests · Directory: `vacation_requests` · Internal ID: `agent_02` · Route: `/agents/vacation_requests` · Display: Vacation Requests · Agent type: **TBD — pending owner framework** · Responsibilities: TBD · Prohibited: inventing entitlements, direct provider calls, competing orchestration, fabricated approvals.

## B. Mandatory Technology Stack Rules
Backend: Python 3.11+, Flask, REST, Pydantic, Pytest. Frontend: HTML5, CSS3, vanilla JS ES6+, Fetch, Vite (build only). AI: Kilo Gateway (exclusive), LangGraph, LangChain. Storage: PostgreSQL, pgvector, Redis when required. Deployment/Quality: Docker, Compose, Nginx, Gunicorn, Ruff, MyPy. No alternative frameworks, no direct provider calls, no duplicated integrations, no hardcoded credentials, env config, no unapproved deps.

## C. Existing Orchestrator Integration Guide (real code)
Identified by internal ID `agent_02` (catalog `backend/app/agents/catalog.py`; registry `backend/app/orchestration/agent_registry.py`). ID→directory `agent_02`↔`vacation_requests` (catalog only). Register by subclassing `BaseAgent` (`agent_id="agent_02"`), auto via `__init_subclass__`; keep catalog synced. Implement `execute(input)`/override `validate_input`. Node `agent_agent_02` (`graph_builder.py`) calls `BaseAgent.get_registered("agent_02")().execute(state["input"])`. Schemas in `agent_02/schemas.py`. State `AgentState` read-only. Lifecycle as platform. Result→task record→`GET /api/tasks/{id}`. Errors raise/`report_error`. Logging `app.core.logging`. Permissions via `permission_requirements` (enforced at `check_permissions`, currently no-op). Inter-agent only via orchestrator. Test: `POST /api/tasks {"agent_id":"agent_02"}`.

## D. Restrictions
No separate orchestrator; no bypass; no ID changes without approval; no duplicate registration; no shared-contract changes without coordination; no hardcoded secrets; no direct provider calls; no duplicated utilities; no unapproved deps; no editing other agents; no breaking APIs; no mock data for real workflows; no claiming unimplemented features work.

## E. Developer Workflow
Read README → this rulebook → `docs/ARCHITECTURE.md` → BaseAgent/orchestrator → configure env (`RUN_AND_ENV.md`) → implement in `backend/app/agents/agent_02/` → tests → independent test → orchestrator test → update docs/status → Git workflow (`docs/TEAM_DEVELOPMENT_GUIDE.md`).

## F. Agent-Type Classification
**TBD — pending owner framework.** Do not invent. When supplied, document type, justification, implications, tools, behavior, restrictions, tests.

## Candidate Context (illustrative only — NOT an assignment)
Brief "leave / absence management" family referenced only to aid owner mapping.