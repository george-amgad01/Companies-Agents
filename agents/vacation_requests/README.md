# Vacation Requests — Agent README

> **Status:** `pending_configuration`. Business responsibilities are **TBD — Project Owner Input Required** (master prompt §13). Functional source of truth for the assigned developer. No business logic invented.

## 1. Agent Name and Overview
- **Business name:** Vacation Requests
- **Internal ID:** `agent_02`
- **Directory:** `agents/vacation_requests`
- **Frontend route:** `/agents/vacation_requests`
- **Display name:** Vacation Requests
- **Agent type:** TBD — pending owner framework

One of six specialists behind the single central orchestrator; registered slot returning `pending_configuration`.

## 2. Main Purpose
TBD. (Candidate family: leave / absence management — **not confirmed**.)

## 3. Business Problem It Solves
TBD.

## 4. Target Users / Departments
TBD (candidates: employees, managers, HR).

## 5. Main Responsibilities
TBD.

## 6. Responsibilities Outside Scope
Inventing leave entitlements or labor-law rules; direct provider calls; bypassing orchestrator; fabricating approvals.

## 7. Detailed Use Cases
TBD.

## 8. Expected Input
TBD (currently generic JSON).

## 9. Expected Output
Structured dict; currently `pending_configuration`, `implemented:false`.

## 10. Main Workflow
1. `POST /api/tasks` with `agent_id=agent_02`. 2. Orchestrator validates/routes to `agent_agent_02`. 3. `Agent02.execute` (placeholder). 4. Result visible at `/agents/vacation_requests`.

## 11. Agent Architecture
`BaseAgent` subclass in `backend/app/agents/agent_02/`; schemas/tools alongside. Hybrid expected pending spec.

## 12. Required Tools and Integrations
TBD. LLM via `KiloGatewayClient`.

## 13. Data Requirements
TBD.

## 14. Interaction With Other Agents
None assigned.

## 15. Integration With the Central Orchestrator
Auto-registered; slot `agent_02`; keep synced (see rulebook §C).

## 16. Implementation Phases
Spec → schemas → tools/permissions → execute → ready → tests.

## 17. Detailed Development Plan
Obtain spec; define Pydantic I/O; complete modules; read `state["input"]`; deterministic checks + bounded AI; return structured dict; unit/contract/orchestration tests; set `ready` in class + catalog; verify `/api/tasks`.

## 18. Required Backend Modules
`backend/app/agents/agent_02/*`; shared orchestration + Kilo client.

## 19. Required Frontend Functionality
Page `/agents/vacation_requests` (built): overview, workspace, execution info, workflow, docs. Add business fields once specified.

## 20. Testing Strategy
Unit/contract/orchestration/acceptance.

## 21. Acceptance Criteria
Defined with spec; until then truthful `pending_configuration`.

## 22. Current Implementation Status
Placeholder — **implemented and tested** (returns pending).

## 23. Known Limitations
No business logic; no tools; in-memory store.

## 24. Pending Dependencies and Decisions
Owner spec; agent-type framework; Kilo credentials; data access.

## Candidate Context (illustrative only — NOT an assignment)
Brief "leave / absence management" family referenced only to aid owner mapping.