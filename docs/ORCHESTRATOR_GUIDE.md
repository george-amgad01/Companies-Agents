# Company Agent Platform — Orchestrator Guide

**Status:** Verified against `D:\Agent\backend\app\orchestration\*` on 2026-12-04.
This guide describes the **real** orchestrator and how a future specialized agent integrates with it. It does not describe hypothetical APIs.

## 1. Components (actual files)

| File | Class / Function | Role |
|---|---|---|
| `orchestration/orchestrator.py` | `CentralOrchestrator`, `get_orchestrator()` | Task submission, in-memory store, status, health |
| `orchestration/graph_builder.py` | `build_graph()`, `_make_agent_node()`, `_agent_result_router()` | Builds/compiles the LangGraph StateGraph |
| `orchestration/state.py` | `AgentState` (TypedDict) | Shared state schema |
| `orchestration/router.py` | `route_to_agent()`, `validate_agent_availability()` | Conditional routing (note: `validate_agent_availability` currently unused) |
| `orchestration/agent_registry.py` | `AgentRegistry`, `get_agent_registry()`, `AGENT_SLOTS` | Six-slot registry |
| `agents/base/base_agent.py` | `BaseAgent`, `PlaceholderAgent` | Agent contract + auto-registration |

## 2. Responsibilities (implemented)
1. Receive task (`submit_task`).
2. Validate `agent_id` present and registered (else `AgentNotFoundError` → 404).
3. Create task record in `_task_store`.
4. Build initial `AgentState` and invoke the graph.
5. Route via conditional edges to `agent_{agent_id}`.
6. Collect structured `output`, set `status`, persist.
7. Expose `status()` and `health_check()`.

> Not yet implemented (planned): real permission enforcement, retries, idempotency, persistent store, multi-agent delegation, human approval checkpoints. Do not assume these exist.

## 3. Graph Nodes (verified)
`intake → validate → check_permissions → prepare_state → dispatch → agent_{agent_id} → collect_result → update_status → END`, plus `error_handler → END` and `placeholder_agent → collect_result`.

- `validate` fails the task if `agent_id` missing or not registered.
- `check_permissions` currently only sets `permission_checked = True` (no-op).
- `_make_agent_node(agent_id)`:
  - `BaseAgent.get_registered(agent_id)` present → `agent.execute(state["input"])` → `status="completed"`;
  - absent → `status="pending_configuration"`, routed to `placeholder_agent`.
- `_agent_result_router`: `failed→error_handler`, `pending_configuration→placeholder_agent`, else `collect_result`.
- Fallback `_FallbackGraph` used only if LangGraph import fails.

## 4. Agent Registry (verified)
Six slots `agent_01`…`agent_06` sourced from the authoritative catalog `app/agents/catalog.py` (internal ID ↔ business name ↔ directory ↔ display name ↔ route ↔ type ↔ status); `AgentRegistry.initialize()` loads them; `get_agent_registry()` is a singleton. Methods: `list_agents`, `get_agent`, `get_agent_ids`, `agent_count`, `ready_count`, `is_registered`, `update_agent_status`.

## 5. How to add a specialized agent (concrete steps)
1. Create/implement `app/agents/agent_0N/agent.py` subclassing `BaseAgent`.
2. Set `agent_id = "agent_0N"`, `implementation_status = "ready"`, fill `capabilities`, `input_schema`, `output_schema`, `permission_requirements`.
3. `BaseAgent.__init_subclass__` auto-registers the class in `_REGISTERED_AGENTS` (keyed by `agent_id`).
4. Ensure the **slot** in `AgentRegistry` is also marked ready (`update_agent_status(agent_id, "registered", "ready")`) so both registries agree.
5. Implement `execute(input)` returning a structured dict; override `validate_input` to enforce `input_schema`.
6. The graph already builds a node per registry slot; no graph change needed for a slot that already exists.
7. Add unit + integration tests; verify `/api/tasks` returns the real result (not `pending_configuration`).

## 6. Placeholder behaviour (verified)
Unimplemented slots return:
```json
{"agent_id":"agent_0N","result":"pending_configuration",
 "message":"Agent is registered but has no specialized implementation yet. Awaiting project owner specification.",
 "implemented": false}
```
Never fabricate success.

## 7. API surface used by the orchestrator
- `GET /api/orchestrator/status` → `{initialized, graph_compiled, agents_registered, agents_ready}`
- `POST /api/tasks` → 202 task record
- `GET /api/tasks/{task_id}` → task status/output/history

## 8. Integration rules for agents
- Do not create a competing orchestrator or a second registry.
- Do not call other agents directly; coordinate only via orchestrator-approved workflows.
- All LLM calls via `KiloGatewayClient`.
- Declare permissions; enforcement is added at the `check_permissions` hook (interface reserved).
- Return structured output; report errors via `report_error()` or raised exceptions caught by the node.

## 9. Known limitations
`check_permissions` no-op; `validate_agent_availability` unused; in-memory store not multi-worker safe; no retries/idempotency. See `PROJECT_REVIEW_AND_GAP_ANALYSIS.md`.