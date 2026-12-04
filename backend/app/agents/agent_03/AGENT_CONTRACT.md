# Agent 03 — Agent Contract

**Agent ID:** `agent_03` · **Slot:** 3 of 6 · **Status:** pending_configuration

## Section A — Technology Stack Rules (mandatory)
Python 3.11+; Flask; Pydantic; LangChain; LangGraph; **Kilo Gateway exclusive**; PostgreSQL+pgvector; Redis where justified; existing `BaseAgent`/`CentralOrchestrator`/`AgentRegistry`; security rules. No frontend framework, no competing orchestration, no hardcoded credentials, no fabricated results.

## Section B — Existing Orchestrator Integration Guide (real code)
Subclass `BaseAgent` (`agent_id="agent_03"`) → auto-register → keep `AGENT_SLOTS` synced. Metadata via class attrs/`metadata()`. Override `validate_input()`. Read `state["input"]`; do not mutate `AgentState`. Entry: `agent_agent_03` node calls `execute()`. Tools in `agent_03/tools.py`. LLM via `get_kilo_client()`. Return structured dict → `GET /api/tasks/{id}`. Errors via raise/`report_error()`. Permissions declared; enforced at `check_permissions` (no-op today). Inter-agent only via orchestrator.
Code refs: `backend/app/agents/base/base_agent.py`, `backend/app/agents/agent_03/agent.py`, `backend/app/orchestration/*`.

## Section C — Project-Owner Specification
**Status: Not yet supplied (TBD).** Map spec to type/control, modules, tools, I/O, workflow, deps, integration, testing. Do not invent responsibilities.

## Candidate Context (illustrative only — NOT an assignment)
Brief "finance / invoice & accounts payable" family referenced only to aid owner mapping; not assigned to Agent 03.