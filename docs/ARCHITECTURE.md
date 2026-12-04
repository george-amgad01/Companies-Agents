# Company Agent Platform — Architecture

**Status:** Foundation release, verified 2026-12-04. Reflects the actual code in `D:\Agent`.

## 1. Overview
One shared Company Automation Intelligence Platform for SMEs. A single Flask backend exposes a REST API over a LangGraph central orchestrator, which dispatches tasks to one of exactly six registered agent slots through the shared `BaseAgent` contract. All LLM access goes through the centralized Kilo Gateway client. A vanilla HTML/CSS/JS (Vite) frontend consumes the real API. PostgreSQL + pgvector and Redis are configured but not yet connected (in-memory task store in the foundation).

## 2. Verified Runtime Topology

```
┌─────────────────────────────────────────────────────────────┐
│ Frontend (Vite, vanilla HTML/CSS/JS)                        │
│  Dashboard · Six-Agent Overview · Orchestrator Console      │
└───────────────┬─────────────────────────────────────────────┘
                │ Fetch  /api/*   (Vite proxy → :5000)
┌───────────────▼─────────────────────────────────────────────┐
│ Flask app  (app/__init__.py: create_app)                    │
│  Blueprints: health, agents, orchestrator, tasks            │
│  Pydantic schemas: api/schemas/*                            │
└───────────────┬─────────────────────────────────────────────┘
                │
┌───────────────▼─────────────────────────────────────────────┐
│ CentralOrchestrator (orchestration/orchestrator.py)         │
│  submit_task → LangGraph StateGraph (graph_builder.py)      │
│  Nodes: intake→validate→check_permissions→prepare_state→    │
│         dispatch→agent_{id}→collect_result→update_status    │
│         (+ error_handler, placeholder_agent)                │
└───────┬───────────────────────────────┬─────────────────────┘
        │                               │
┌───────▼──────────────┐   ┌────────────▼─────────────────────┐
│ AgentRegistry (6 slots)│  │ KiloGatewayClient (exclusive LLM) │
│ agent_01 … agent_06    │   │ not_configured until creds set    │
└───────┬──────────────┘   └───────────────────────────────────┘
        │ BaseAgent.get_registered(agent_id).execute(input)
┌───────▼─────────────────────────────────────────────────────┐
│ agents/base/base_agent.py  +  agents/agent_01 … agent_06     │
└─────────────────────────────────────────────────────────────┘
        │ (future) SQL / Redis
┌───────▼─────────────────────────────────────────────────────┐
│ PostgreSQL + pgvector        Redis (cache/state/queue)       │
└─────────────────────────────────────────────────────────────┘
```

## 3. Logical Layers (from the brief)

| Layer | Responsibility | Where (actual) |
|---|---|---|
| 1 Company context & identity | tenants, departments, employees, policies | `config/settings.py` (partial) |
| 2 Workflow registry | module definitions, triggers, permissions | `orchestration/agent_registry.py` |
| 3 Central orchestrator + runtime | dispatch, sequence, monitor | `orchestration/{orchestrator,graph_builder,router,state}.py` |
| 4 Agent intelligence | base contract + per-agent impls | `agents/base/base_agent.py`, `agents/agent_0N/` |
| 5 Knowledge, policies, memory | structured data, RAG, policy engine | `rag/`, `memory/` (placeholders) |
| 6 Governance, verification, audit | approvals, verifier, logs | `core/`, task store (partial) |

## 4. Core Data Flow (verified)
1. Frontend `POST /api/tasks { agent_id, input, metadata }`.
2. `CentralOrchestrator.submit_task()` validates `agent_id` against `AgentRegistry`; unknown → 404 `agent_not_found`.
3. A task record is created in the in-memory `_task_store`.
4. The compiled LangGraph executes the lifecycle nodes.
5. `dispatch` conditionally routes to `agent_{agent_id}`.
6. The agent node resolves `BaseAgent.get_registered(agent_id)`:
   - class present → `execute(input)` → `status = completed`;
   - absent → `status = pending_configuration` → `placeholder_agent` node.
7. `collect_result → update_status`; result persisted to the task record.
8. Frontend polls `GET /api/tasks/{task_id}`.

## 5. Six-Agent Architecture
Exactly six slots, defined in the authoritative catalog `backend/app/agents/catalog.py` (single source of truth). Internal IDs are stable; directory names are organizational; display names/routes are user-facing.

| ID | Directory | Display | Route |
|---|---|---|---|
| agent_01 | email | Email | /agents/email |
| agent_02 | vacation_requests | Vacation Requests | /agents/vacation_requests |
| agent_03 | customer_complaints | Customer Complaints | /agents/customer_complaints |
| agent_04 | cv_role | CV & Role | /agents/cv_role |
| agent_05 | new_employee | New Employee | /agents/new_employee |
| agent_06 | meeting | Meeting | /agents/meeting |

Each agent's executable code lives in `backend/app/agents/agent_0N/` (subclass `BaseAgent`); docs live in `agents/<directory>/`. Names/responsibilities/types are **owner-defined** and currently `pending_configuration`/TBD.

## 5a. Frontend
Hash-routed SPA (vanilla JS): `#/` dashboard, `#/orchestrator`, `#/agents/<directory>`. Sidebar built from the catalog API. No framework.

## 6. Shared State and Context
`AgentState` (TypedDict, `total=False`): `task_id, agent_id, input, output, status, error, metadata, history, current_step, permission_checked, registration_checked`. Agents read only their `input` slice and must not mutate shared state directly. Task IDs are `task_<12hex>`; history is a list of step dicts. Sensitive data must not be copied into shared state; references/IDs only.

## 7. Kilo Gateway Integration
`app/integrations/kilo_gateway/__init__.py` (`KiloGatewayClient`) is the single LLM layer: `is_configured()`, `chat()`, `status()`. Missing creds → `not_configured`; no fake LLM; no direct provider calls. `client.py` is currently a stub (see gap analysis).

## 8. LangChain / LangGraph
LangGraph genuinely builds/compiles the workflow. LangChain is a declared dependency but not yet used in code (no chat model/prompt/retriever/structured-output). Planned: a thin LangChain chat wrapper over the Kilo client.

## 9. Security & Permission Boundaries
Tenant isolation, least privilege, no secrets in logs/prompts, untrusted external input, approval gates for high-impact actions. Foundation has **no authentication**; `SECRET_KEY` dev default guarded only by `core/security.require_secret_key()` (not called at startup). `.env` gitignored.

## 10. Deployment
Docker Compose: postgres(pgvector) + redis + backend(Gunicorn) + frontend(Vite dev) + nginx. **Note:** `nginx.conf` is referenced but missing in the foundation (see gap analysis). Production WSGI: Gunicorn `app:create_app()`.

## 11. Known Architectural Limitations
In-memory task store (not multi-worker safe); no-op permission node; unused `validate_agent_availability`; duplicate schema models; LangChain unused; no agent-detail view. See `PROJECT_REVIEW_AND_GAP_ANALYSIS.md` §19–§23.