# Meeting — Agent README

> **Status:** `pending_configuration`. Business responsibilities **TBD — Project Owner Input Required** (master prompt §13). Functional source of truth. No business logic invented.

## 1. Agent Name and Overview
- **Business name:** Meeting
- **Internal ID:** `agent_06`
- **Directory:** `agents/meeting`
- **Frontend route:** `/agents/meeting`
- **Display name:** Meeting
- **Agent type:** TBD — pending owner framework

One of six specialists behind the single central orchestrator; registered slot returning `pending_configuration`.

## 2. Main Purpose
TBD. (Candidate family: meeting intelligence & follow-up — **not confirmed**.)

## 3. Business Problem It Solves
TBD.

## 4. Target Users / Departments
TBD (candidates: managers, employees).

## 5. Main Responsibilities
TBD.

## 6. Responsibilities Outside Scope
Inferring commitments from ambiguous speech; direct provider calls; bypassing orchestrator; fabricating action items.

## 7. Detailed Use Cases
TBD.

## 8. Expected Input
TBD (currently generic JSON).

## 9. Expected Output
Structured dict; currently `pending_configuration`.

## 10. Main Workflow
1. `POST /api/tasks` `agent_id=agent_06`. 2. Route to `agent_agent_06`. 3. `Agent06.execute` (placeholder). 4. Result at `/agents/meeting`.

## 11. Agent Architecture
`BaseAgent` subclass in `backend/app/agents/agent_06/`. Hybrid expected pending spec.

## 12. Required Tools and Integrations
TBD. LLM via `KiloGatewayClient`.

## 13. Data Requirements
TBD.

## 14. Interaction With Other Agents
None assigned.

## 15. Integration With the Central Orchestrator
Auto-registered; slot `agent_06`; keep synced (rulebook §C).

## 16. Implementation Phases
Spec → schemas → tools → execute → ready → tests.

## 17. Detailed Development Plan
Obtain spec; Pydantic I/O; complete modules; read `state["input"]`; deterministic + bounded AI; structured return; tests; set ready (class + catalog); verify `/api/tasks`.

## 18. Required Backend Modules
`backend/app/agents/agent_06/*`; shared orchestration + Kilo.

## 19. Required Frontend Functionality
Page `/agents/meeting` (built). Add business fields once specified.

## 20. Testing Strategy
Unit/contract/orchestration/acceptance.

## 21. Acceptance Criteria
Defined with spec; until then truthful pending.

## 22. Current Implementation Status
Placeholder — **implemented and tested**.

## 23. Known Limitations
No business logic; no tools; in-memory store.

## 24. Pending Dependencies and Decisions
Owner spec; agent-type framework; Kilo credentials; data access.

## Candidate Context (illustrative only — NOT an assignment)
Brief "meeting intelligence & follow-up" family referenced only to aid owner mapping.