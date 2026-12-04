# Agent 02 — Agent Contract

**Agent ID:** `agent_02` · **Slot:** 2 of 6 · **Status:** pending_configuration

## Section A — Technology Stack Rules (mandatory)
- Python 3.11+; Flask backend (REST/JSON); Pydantic schemas.
- LangChain (AI integrations/tools/retrievers/prompts/structured output); LangGraph (orchestration).
- **Kilo Gateway exclusive LLM gateway — no direct provider calls.**
- PostgreSQL + pgvector where required; Redis where justified.
- Existing shared interfaces (`BaseAgent`, `CentralOrchestrator`, `AgentRegistry`) — no second registry/orchestrator.
- Security: tenant isolation, least privilege, no secrets in logs/prompts, untrusted input, approval gates.
- Must not introduce a frontend framework, competing orchestration, hardcoded credentials, or fabricated results.

## Section B — Existing Orchestrator Integration Guide (real code)
- **Registration:** subclass `BaseAgent` with `agent_id="agent_02"`; auto-registered via `__init_subclass__`; slot in `AGENT_SLOTS`. Keep both synced.
- **Metadata:** class attributes exposed via `metadata()`.
- **Input validation:** override `validate_input()`; orchestrator validates registration in `_node_validate`.
- **Shared state:** reads `state["input"]`; must not mutate `AgentState`.
- **Entry point:** `agent_agent_02` node (`_make_agent_node`) calls `execute(input)`.
- **Tools:** declare in `agent_02/tools.py`; respect `permission_requirements`.
- **Kilo Gateway:** `get_kilo_client()` only.
- **Results:** structured dict → task record → `GET /api/tasks/{id}`.
- **Errors:** raise or `report_error()`.
- **Permissions:** declared; enforced at `check_permissions` (no-op today; platform-wide fix planned).
- **Status:** `submitted/validated/completed/failed/pending_configuration`.
- **Inter-agent:** only via orchestrator-approved workflows; never direct.

Code refs: `backend/app/agents/base/base_agent.py`, `backend/app/agents/agent_02/agent.py`, `backend/app/orchestration/{graph_builder,orchestrator,agent_registry,state}.py`.

## Section C — Project-Owner Specification
**Status: Not yet supplied (TBD — Project Owner Input Required).**
When supplied, map to: agent type/control style, modules, tools+schemas, I/O Pydantic, workflow, dependencies, orchestrator integration, testing/acceptance. Do not invent responsibilities.

## Candidate Context (illustrative only — NOT an assignment)
Brief "HR / people operations" family referenced only to aid owner mapping; not assigned to Agent 02.