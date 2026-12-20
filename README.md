# Company Agent Platform

**Product working name:** Company Agent
**Product category:** Company Automation Intelligence Platform
**Target customers:** SMEs
**Status:** Foundation + team-ready docs/frontend (verified 2026-12-04)
**Approved stack:** Python 3.11+ · Flask · Pydantic · LangChain · LangGraph · Kilo Gateway · PostgreSQL + pgvector · Redis · HTML5/CSS3/JS (Vite) · Docker · Gunicorn · Nginx

---

## Table of Contents
1. [Project Overview](#1-project-overview)
2. [Product Vision](#2-product-vision)
3. [Business Problems Addressed](#3-business-problems-addressed)
4. [Target Customers](#4-target-customers)
5. [Main Platform Capabilities](#5-main-platform-capabilities)
6. [The Six Agents](#6-the-six-agents)
7. [Agent-Type Classification](#7-agent-type-classification)
8. [Complete Architecture](#8-complete-architecture)
9. [Architecture Diagram](#9-architecture-diagram)
10. [Project Directory Structure](#10-project-directory-structure)
11. [Technology Stack](#11-technology-stack)
12. [Backend Architecture](#12-backend-architecture)
13. [Frontend Architecture](#13-frontend-architecture)
14. [Central Orchestrator](#14-central-orchestrator)
15. [Agent Registry and BaseAgent](#15-agent-registry-and-baseagent)
16. [Agent Execution Lifecycle](#16-agent-execution-lifecycle)
17. [Agent-to-Orchestrator Communication](#17-agent-to-orchestrator-communication)
18. [API Overview](#18-api-overview)
19. [Database and Storage](#19-database-and-storage)
20. [Kilo Gateway](#20-kilo-gateway)
21. [LangChain and LangGraph Usage](#21-langchain-and-langgraph-usage)
22. [Environment Variables](#22-environment-variables)
23. [Installation Requirements](#23-installation-requirements)
24. [Windows PowerShell Setup](#24-windows-powershell-setup)
25. [Run the Backend](#25-run-the-backend)
26. [Run the Frontend](#26-run-the-frontend)
27. [Access the Application](#27-access-the-application)
28. [Submit Tasks](#28-submit-tasks)
29. [Develop an Individual Agent](#29-develop-an-individual-agent)
30. [Team Development Workflow](#30-team-development-workflow)
31. [Testing Commands](#31-testing-commands)
32. [Deployment Architecture and Status](#32-deployment-architecture-and-status)
33. [Security and Permissions](#33-security-and-permissions)
34. [Current Implementation Status](#34-current-implementation-status)
35. [Known Limitations](#35-known-limitations)
36. [Pending Integrations and Dependencies](#36-pending-integrations-and-dependencies)
37. [Future Roadmap](#37-future-roadmap)
38. [Documentation Links](#38-documentation-links)

---

## 1. Project Overview
Company Agent is an intelligent operating and automation platform for businesses. It helps a company understand how work is performed, discover repetitive and inefficient processes, convert suitable processes into controlled policy-aware workflows, coordinate work across departments, and verify that records and actions were actually completed. It is **one shared system** with six specialist agents behind a single central orchestrator — not six independent applications.

## 2. Product Vision
Move a company from *"employees coordinate every step manually and managers chase status"* to *"the system understands the request, retrieves authorized information, applies configured rules, performs permitted steps, requests human decisions only when necessary, verifies the outcome, and keeps everyone informed."* See `docs/PROJECT_CONCEPT.md`.

## 3. Business Problems Addressed
Manual cross-system coordination (email, HR, finance, CRM, inventory), repeated data entry, forgotten follow-ups, inconsistent policy application, approval bottlenecks, and lack of verifiable evidence that actions completed.

## 4. Target Customers
SMEs with multiple employees, approval levels, several disconnected tools, and repetitive work across HR, finance, procurement, customer service, sales, operations, and IT.

## 5. Main Platform Capabilities
Company/tenant context · workflow registry · central orchestration (LangGraph) · six-slot agent registry · shared `BaseAgent` contract · Kilo Gateway LLM access · structured task API + frontend · governance hooks (permissions, approvals, verification, audit).

## 6. The Six Agents
Internal IDs are stable; directory names are organizational; display names are user-facing. **Business responsibilities are owner-defined (master prompt §13, currently placeholder) — not invented.**

| Internal ID | Directory | Display Name | Frontend Route | Type | Status |
|---|---|---|---|---|---|
| `agent_01` | `email` | Email | `/agents/email` | TBD | ready (implemented, tested) |
| `agent_02` | `vacation_requests` | Leave Management | `/agents/vacation_requests` | TBD | implemented; not production-ready (see `docs/AGENT_02_IMPLEMENTATION_STATUS.md`) |
| `agent_03` | `customer_complaints` | Customer Complaints | `/agents/customer_complaints` | TBD | implemented (deterministic) |
| `agent_04` | `cv_role` | CV & Role | `/agents/cv_role` | TBD | implemented (deterministic) |
| `agent_05` | `new_employee` | New Employee | `/agents/new_employee` | TBD | pending_configuration |
| `agent_06` | `meeting` | Meeting | `/agents/meeting` | TBD | implemented (requires Kilo Gateway credentials) |

Per-agent docs: `agents/<directory>/README.md` and `agents/<directory>/AGENT_INFORMATION_AND_RESTRICTIONS.md`.

## 7. Agent-Type Classification
The owner-provided agent-type framework (master prompt §13) is **not yet supplied**. All six agents are therefore `agent_type = TBD`. Do not invent classifications. When supplied, record the type and justification in each agent's `AGENT_INFORMATION_AND_RESTRICTIONS.md` §F.

## 8. Complete Architecture
Single Flask app → REST API → `CentralOrchestrator` → LangGraph `StateGraph` → `AgentRegistry` (six slots, sourced from the authoritative catalog) → `BaseAgent.execute()`. All LLM calls go through `KiloGatewayClient`. A vanilla-JS (Vite) SPA consumes the real API.

## 9. Architecture Diagram
```
Frontend (Vite, vanilla JS)  — Dashboard · 6 Agent pages · Orchestrator
        │ Fetch /api/*
Flask REST API (health, agents, orchestrator, tasks)
        │
CentralOrchestrator  →  LangGraph StateGraph
        │  intake→validate→check_permissions→prepare_state→dispatch→agent_{id}→collect_result→update_status
        ▼
AgentRegistry (6 slots from app/agents/catalog.py)  ──►  BaseAgent.execute(input)
        │                                                   │
        └── KiloGatewayClient (exclusive LLM; not_configured until creds set)
```

## 10. Project Directory Structure
```
D:\Agent\
├── agents/                         # Per-agent documentation (source of truth)
│   ├── email/            ├── vacation_requests/     ├── customer_complaints/
│   ├── cv_role/          ├── new_employee/          └── meeting/
│   │     (each: README.md, AGENT_INFORMATION_AND_RESTRICTIONS.md)
├── backend/
│   ├── app/
│   │   ├── agents/                 # Executable agent code (internal IDs)
│   │   │   ├── catalog.py          # AUTHORITATIVE mapping (id↔name↔dir↔route↔type)
│   │   │   ├── base/base_agent.py
│   │   │   └── agent_01 … agent_06 (agent.py, schemas.py, tools.py)
│   │   ├── orchestration/          # orchestrator, graph_builder, state, router, agent_registry
│   │   ├── api/routes|schemas/     # REST API
│   │   ├── integrations/kilo_gateway/
│   │   └── config, core, services, repositories, models, memory, rag, utils
│   ├── tests/ (unit, integration, orchestration)
│   └── requirements.txt, pyproject.toml, Dockerfile, .env.example
├── frontend/ (index.html, package.json, vite.config.js, src/js/*, src/css)
├── docs/ (see §38)
├── scripts/ (setup.py, check_environment.py, run_development.py)
├── docker-compose.yml, nginx.conf, .gitignore
├── README.md (this file), RUN_AND_ENV.md, RUN_AND_ENV.txt
└── PROJECT_IDEAS_AND_SCENARIOS.md
```

## 11. Technology Stack
Backend: Python 3.11+, Flask, Pydantic, Pytest. AI: Kilo Gateway (exclusive), LangGraph, LangChain. Storage: PostgreSQL + pgvector, Redis. Frontend: HTML5, CSS3, vanilla JS ES6+, Fetch, Vite (build only). Deployment: Docker, Docker Compose, Nginx, Gunicorn. Quality: Ruff, MyPy.

## 12. Backend Architecture
Flask factory `backend/app/__init__.py`; env-driven Pydantic settings `config/settings.py`; blueprints under `api/routes/`; core exceptions/logging/security; orchestration package; agents package with authoritative `catalog.py`; centralized Kilo client.

## 13. Frontend Architecture
Hash-routed SPA (no framework). `src/js/app.js` boots, fetches the catalog, builds the sidebar, and routes: `#/` dashboard, `#/orchestrator`, `#/agents/<directory>`. Reusable components (`nav`, `status-badge`, `agent-card`, `task-list`) and views (`dashboard`, `agent-page`, `orchestrator`). All data from the real API; no mock results.

## 14. Central Orchestrator
`CentralOrchestrator` (`backend/app/orchestration/orchestrator.py`) validates tasks, creates a task record, and invokes the compiled LangGraph. It is the single orchestration layer; agents must not create competing orchestrators.

## 15. Agent Registry and BaseAgent
`AgentRegistry` loads six slots from `app/agents/catalog.py` (single source of truth). `BaseAgent.__init_subclass__` auto-registers agent classes by `agent_id`. The graph resolves the class via `BaseAgent.get_registered(agent_id)`. Keep the catalog slot and the class in sync when implementing an agent.

## 16. Agent Execution Lifecycle
`submitted → validated → check_permissions → prepared → dispatched → completed | failed | pending_configuration`. Each step is recorded in the task `history`.

## 17. Agent-to-Orchestrator Communication
Agents receive `state["input"]`, return a structured dict, and never call one another directly. Cross-agent behavior is only via orchestrator-approved workflows (planned).

## 18. API Overview
| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Platform info |
| GET | `/api/health` | Health |
| GET | `/api/orchestrator/status` | Orchestrator status |
| GET | `/api/agents` | List agents (catalog fields) |
| GET | `/api/agents/{agent_id}` | Agent details |
| POST | `/api/tasks` | Submit task (202) |
| GET | `/api/tasks/{task_id}` | Task status/output |
| GET | `/api/tasks` | Task history |

See `docs/API_CONTRACTS.md`.

### Email Agent API (agent_01)
| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/agents/email/status` | Agent, database and LLM readiness |
| GET | `/api/agents/email/stats` | Totals and per-priority counts |
| GET | `/api/agents/email/emails` | Stored emails (`priority`, `status`, `q`, `limit`, `ranked`) |
| POST | `/api/agents/email/emails` | Import one email / a list / `{"emails": [...]}` |
| GET | `/api/agents/email/emails/{email_id}` | Full processing details |
| GET | `/api/agents/email/emails/{email_id}/summary` | Summary view |
| GET | `/api/agents/email/emails/{email_id}/priority` | Priority, explanation, confidence |
| POST | `/api/agents/email/emails/{email_id}/process` | Process or reprocess (`{"force": true}`) |
| POST | `/api/agents/email/process` | Process named emails or every pending one |
| GET | `/api/agents/email/ranked` | Emails ordered by priority, then deadline |
| POST | `/api/agents/email/analyze` | Summarise + classify without storing |
| POST | `/api/agents/email/samples` | Import the realistic sample set |

The same work is reachable through the orchestrator: `POST /api/tasks` with `{"agent_id": "agent_01", "input": {"action": "stats"}}`.

## 19. Database and Storage
PostgreSQL + pgvector (primary), Redis (cache/state). The platform **task store is in-memory** (persistence/migrations still pending). The **Email Agent owns real SQLAlchemy tables** (`email_agent_emails`) created at startup; it uses `DATABASE_URL` when PostgreSQL is reachable and falls back to a local SQLite file (`backend/data/email_agent.db`) so the agent runs without Docker. The active dialect is always reported by `/api/agents/email/status`.

## 20. Kilo Gateway
`app/integrations/kilo_gateway/__init__.py` (`KiloGatewayClient`) is the exclusive LLM layer. Missing credentials → `not_configured`; no fake LLM; no direct provider calls.

## 21. LangChain and LangGraph Usage
LangGraph genuinely builds/compiles the workflow. LangChain is a declared dependency but not yet used in code (planned chat-model wrapper over the Kilo client).

## 22. Environment Variables
See `backend/.env.example` and `docs/ENVIRONMENT_GUIDE.md`. `.env` is gitignored; never commit real credentials.

## 23. Installation Requirements
Python 3.11+ (3.12 present), Node.js + npm, PostgreSQL + pgvector (optional), Redis (optional), Docker (optional).

## 24. Windows PowerShell Setup
```powershell
cd D:\Agent
py scripts\check_environment.py
py scripts\setup.py
```

## 25. Run the Backend
```powershell
cd D:\Agent\backend
.\.venv\Scripts\Activate.ps1
python -m flask --app app run --debug
```

## 26. Run the Frontend
```powershell
cd D:\Agent\frontend
npm install
npm run dev
```

## 27. Access the Application
- Frontend: http://localhost:5173
- Backend health: http://localhost:5000/api/health
- Dashboard: http://localhost:5173/#/
- Orchestrator: http://localhost:5173/#/orchestrator
- Agent pages: http://localhost:5173/#/agents/email (and the other five directories)

## 28. Submit Tasks
Use the Orchestrator page or:
```powershell
Invoke-RestMethod -Method Post -ContentType "application/json" `
  -Body '{"agent_id":"agent_01","input":{}}' `
  -Uri "http://localhost:5000/api/tasks"
```
Placeholder agents return `pending_configuration` (truthful).

## 29. Develop an Individual Agent
1. Read `agents/<directory>/README.md` and `AGENT_INFORMATION_AND_RESTRICTIONS.md`.
2. Implement business logic in `backend/app/agents/agent_0N/` (keep `agent_id`).
3. Set `implementation_status="ready"` in the class and the catalog slot.
4. Add tests; verify `POST /api/tasks` returns a real result.
5. Update the agent docs and `docs/IMPLEMENTATION_STATUS.md`.

## 30. Team Development Workflow
See `docs/TEAM_DEVELOPMENT_GUIDE.md` for ownership boundaries, Git workflow, shared-contract protection, testing standards, and onboarding.

## 31. Testing Commands
```powershell
cd D:\Agent\backend
.\.venv\Scripts\python.exe -m pytest -q      # 304 passed, 1 skipped (verified 2026-12-19)
cd D:\Agent\frontend
npm run build                                 # succeeds (verified)
```

## 32. Deployment Architecture and Status
Docker Compose: postgres(pgvector) + redis + backend(Gunicorn) + frontend(Vite) + nginx. `nginx.conf` now present. **Not run/verified in this environment.** No authentication; in-memory store.

## 33. Security and Permissions
Tenant isolation, least privilege, no secrets in logs/prompts, untrusted external input, approval gates for high-impact actions, `.env` gitignored. **No authentication in the foundation.** `check_permissions` is a no-op (planned).

## 34. Current Implementation Status
Verified: Flask app, config, API, LangGraph orchestrator, six-slot registry from catalog, BaseAgent, Kilo client, full frontend (dashboard + 6 agent pages + orchestrator), 20 tests, frontend build, E2E smoke. See `docs/IMPLEMENTATION_STATUS.md`.

## 35. Known Limitations
Five of six agents still await their owner specification; in-memory task store (not multi-worker safe); no auth; RAG/memory placeholders; external integrations documented only; Kilo credentials absent (the Email Agent then uses its deterministic engine and labels the record accordingly); no email provider connected (import only, nothing is sent or deleted); LangChain unused; `check_permissions` no-op.

## 36. Pending Integrations and Dependencies
Owner six-agent specifications + agent-type framework; Kilo Gateway credentials; PostgreSQL/Redis; HRIS/ERP/CRM/email connectors; customer policies/approval rules.

## 37. Future Roadmap
Receive specs → harden foundation (repository, permissions, consistency, agent-detail already added) → implement each agent → PostgreSQL persistence + verifier → RAG/memory → auth/multi-tenant → cross-agent workflows.

## 38. Documentation Links
- `docs/PROJECT_REVIEW_AND_GAP_ANALYSIS.md`, `docs/PROJECT_CONCEPT.md`, `docs/PROJECT_IMPLEMENTATION_PLAN.md`
- `docs/ARCHITECTURE.md`, `docs/ORCHESTRATOR_GUIDE.md`, `docs/AGENT_REGISTRY.md`, `docs/API_CONTRACTS.md`
- `docs/ENVIRONMENT_GUIDE.md`, `docs/IMPLEMENTATION_STATUS.md`, `docs/TEAM_DEVELOPMENT_GUIDE.md`
- Agent 02 deep-dives: `docs/AGENT_02_ARCHITECTURE_AND_IMPLEMENTATION_PLAN.md`, `docs/AGENT_02_IMPLEMENTATION_STATUS.md`, `docs/RUNBOOK_LEAVE_AGENT.md`, `docs/LEAVE_POLICY_CONFIG.md`
- `RUN_AND_ENV.md` (root), `RUN_AND_ENV.txt` (root)
- Per-agent: `agents/<directory>/README.md`, `agents/<directory>/AGENT_INFORMATION_AND_RESTRICTIONS.md`

---

*Discover before automating; verify every important write against the authoritative system; never fabricate success. The six agent business specifications and agent-type framework are owner-defined and pending.*