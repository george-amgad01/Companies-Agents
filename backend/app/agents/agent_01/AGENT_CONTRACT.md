# Agent 01 — Agent Contract

**Agent ID:** `agent_01` · **Slot:** 1 of 6 · **Status:** pending_configuration

## Section A — Technology Stack Rules (mandatory)

Agent 01 must obey the project's mandatory stack and must not bypass shared infrastructure:

- Python 3.11+ (project runs 3.12).
- Flask backend architecture (REST/JSON).
- Pydantic for all request/response schemas.
- LangChain for AI integrations, tools, retrievers, prompts, structured output.
- LangGraph for orchestration/workflow execution.
- **Kilo Gateway as the exclusive LLM gateway — no direct provider calls.**
- PostgreSQL + pgvector where semantic/transactional storage is required.
- Redis where caching/queue/shared state is justified.
- Existing shared interfaces: `BaseAgent`, `CentralOrchestrator`, `AgentRegistry` (do not create a second registry/orchestrator).
- Existing security rules: tenant isolation, least privilege, no secrets in logs/prompts, untrusted external input, approval gates for consequential actions.
- Project coding standards (see `PROJECT_IDEAS_AND_SCENARIOS.md` §0 rules 1–10).

Agent 01 must **not**: introduce React/Vue/Angular/Next.js or any frontend framework; introduce a competing orchestration framework; hardcode credentials; fabricate business results.

## Section B — Existing Orchestrator Integration Guide (real code)

### Registration
Subclass `app.agents.base.base_agent.BaseAgent` with `agent_id = "agent_01"`. `BaseAgent.__init_subclass__` auto-registers the class in `_REGISTERED_AGENTS["agent_01"]` on import. The slot metadata lives in `app.orchestration.agent_registry.AGENT_SLOTS` (`agent_01`). Keep both in sync.

Code: `backend/app/agents/base/base_agent.py`, `backend/app/agents/agent_01/agent.py`, `backend/app/orchestration/agent_registry.py`.

### Metadata declaration
Class attributes: `agent_id, name, description, capabilities, status, implementation_status, registration_status, input_schema, output_schema, permission_requirements, execution_interface`; exposed via `metadata()`.

### Input validation
`execute(input: dict)` receives the task input. Override `validate_input(input)` to enforce `input_schema` once defined. The orchestrator validates `agent_id` registration before dispatch (`_node_validate`).

### Shared state access
The graph passes `state.get("input", {})` to `execute()`. Agents read only their input slice and must not mutate `AgentState` directly (`backend/app/orchestration/state.py`).

### Execution entry point
The `agent_agent_01` node in `backend/app/orchestration/graph_builder.py` (`_make_agent_node`) calls `BaseAgent.get_registered("agent_01")().execute(input)` and writes `state["output"]`/`state["status"]`.

### Tool invocation
Declare tools in `backend/app/agents/agent_01/tools.py` as `TOOLS`. Invoke them from `execute()`; include results in output. Respect `permission_requirements`.

### Kilo Gateway usage
Use `app.integrations.kilo_gateway.get_kilo_client()` (or `KiloGatewayClient`). Never call a provider SDK directly.

### Result reporting
Return a structured `dict`. The orchestrator stores it in the task record and exposes it via `GET /api/tasks/{task_id}`. Placeholder: `result:"pending_configuration"`, `implemented:false`.

### Error reporting
Raise exceptions (caught by `_make_agent_node` → `status="failed"`) or return `report_error(exc)`.

### Permission enforcement
Declared via `permission_requirements`. Enforcement hook is `check_permissions` in `graph_builder.py` (currently a no-op; to be implemented platform-wide). Do not self-grant permissions.

### Task status handling
Statuses: `submitted, validated, completed, failed, pending_configuration` (see `orchestrator.py`).

### Inter-agent communication
Only via orchestrator-approved workflows; never call another agent directly. Messages carry correlation/tenant IDs and record references (`PROJECT_IDEAS_AND_SCENARIOS.md` §8.9).

## Section C — Project-Owner Specification

**Status: supplied 2026-12-06** ("Implement the Email Agent in the Existing Companies-Agents Project").
Implemented responsibilities: email summarisation (subject, sender, summary, key points, deadlines, required action, reply needed) and priority classification/ranking (CRITICAL/HIGH/MEDIUM/LOW with explanation, confidence and deadline-aware ordering). Full mapping, files and test results: `docs/EMAIL_AGENT_REPORT.md`.

The original placeholder text is kept below for traceability.

When supplied, map the specification to:
- Agent architecture (type from owner framework) and control style.
- Modules (`agent.py`, `schemas.py`, `tools.py`).
- Tools and tool schemas.
- Inputs/outputs (Pydantic).
- Workflow (LangGraph nodes/edges, if any).
- Dependencies and integrations.
- Orchestrator integration steps.
- Testing criteria and acceptance.

Do not modify, reinterpret, or invent core responsibilities. The specification is the source of truth.

## Candidate Context (illustrative only — NOT an assignment)
Brief "inbound message / email intelligence" family is referenced only to aid owner mapping; not assigned to Agent 01.