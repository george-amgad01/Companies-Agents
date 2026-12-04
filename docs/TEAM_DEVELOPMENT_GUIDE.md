# Team Development Guide

How to work on the Company Agent Platform as a team without redesigning the architecture or breaking other agents.

## 1. Ownership Boundaries

| Area | Owner | Change process |
|---|---|---|
| Shared platform (`backend/app/{config,core,api,integrations,services,repositories,models,memory,rag,utils}`) | Platform team | Coordination + review |
| Orchestrator (`backend/app/orchestration/*`) | Platform team | Coordination + review |
| Agent registry + catalog (`orchestration/agent_registry.py`, `agents/catalog.py`) | Platform team | Coordination + review |
| Shared contracts (`BaseAgent`, `AgentState`, API schemas) | Platform team | Coordination + all-agent check |
| Individual agent (`backend/app/agents/agent_0N/`, `agents/<dir>/`) | Assigned agent developer | Independent (within contract) |
| Frontend (`frontend/*`) | Frontend team | Review |
| Deployment (`docker-compose.yml`, `nginx.conf`, Dockerfiles) | Platform/DevOps | Review |

**Agent developers may change independently:** their agent's `agent.py`, `schemas.py`, `tools.py`, tests, and the agent's docs under `agents/<dir>/`.
**Requires coordination:** anything in shared platform, orchestrator, catalog/registry, `BaseAgent`, `AgentState`, API schemas, or another agent's directory.

## 2. Git Workflow
- Branch naming: `feature/<agent-dir>-<short-desc>` (e.g. `feature/email-intake`), `fix/<...>`, `docs/<...>`.
- Commit messages: imperative, scoped, e.g. `email: add intake schema`.
- Pull requests: describe change, tests run, and affected agents. One reviewer minimum; platform-contract changes need platform-team review.
- Merge: squash to `main`; keep history clean.
- Conflicts: rebase on `main`; never force-push shared branches.

## 3. Independent Agent Development
A developer assigned one agent must be able to: open `agents/<dir>/`, read its README + rulebook, understand the architecture, implement inside `backend/app/agents/agent_0N/` without touching shared code, run unit/contract tests, test through the orchestrator, and submit changes without breaking other agents.

## 4. Shared Contract Protection
Changes to `BaseAgent`, registry/catalog, shared schemas, task lifecycle, `AgentState`, API contracts, or permission/approval interfaces must be checked against **all six agents** before merge. Add/extend tests that iterate the catalog to prove all six still register and route.

## 5. Testing Standards
- **Agent unit tests:** schema + `execute` behavior.
- **Agent contract tests:** `metadata()`, `validate_input`, `status_report`.
- **Backend API tests:** endpoints + error codes.
- **Orchestrator integration tests:** graph routes to each catalog ID; unknown rejected; placeholders truthful.
- **Frontend/backend integration:** build + manual smoke of dashboard, each agent page, orchestrator.
- **Full smoke:** submit a task per agent; expect real result or `pending_configuration`.

Reusable fixtures: use the catalog (`app.agents.catalog.get_catalog()`) to iterate agents instead of hardcoding IDs.

## 6. Onboarding (Windows PowerShell)
```powershell
cd D:\Agent
py scripts\check_environment.py
py scripts\setup.py
# Terminal 1
cd D:\Agent\backend; .\.venv\Scripts\Activate.ps1; python -m flask --app app run --debug
# Terminal 2
cd D:\Agent\frontend; npm install; npm run dev
# Browser
#   http://localhost:5173/#/            (dashboard)
#   http://localhost:5173/#/orchestrator
#   http://localhost:5173/#/agents/email
# Tests
cd D:\Agent\backend; .\.venv\Scripts\python.exe -m pytest -q
```
Then pick an agent from the table in the root README and start in its directory.

## 7. Definition of Done for an Agent
Implemented `execute` (not placeholder) · schemas defined · tools declared with permissions · `implementation_status="ready"` in class + catalog · unit/contract/orchestration tests pass · `POST /api/tasks` returns a real result · docs updated · no shared-contract changes without review.