# Company Agent Platform — Agent Registry

**Status:** Verified 2026-12-04. Source of truth: `backend/app/agents/catalog.py`. Registry: `backend/app/orchestration/agent_registry.py`.

## 1. Authoritative Mapping (single source of truth)

| Slot | Internal ID | Business Name | Directory | Display Name | Route | Type | Implementation |
|---|---|---|---|---|---|---|---|
| 1 | `agent_01` | Email | `email` | Email | `/agents/email` | TBD | pending_configuration |
| 2 | `agent_02` | Vacation Requests | `vacation_requests` | Vacation Requests | `/agents/vacation_requests` | TBD | pending_configuration |
| 3 | `agent_03` | Customer Complaints | `customer_complaints` | Customer Complaints | `/agents/customer_complaints` | TBD | pending_configuration |
| 4 | `agent_04` | CV & Role | `cv_role` | CV & Role | `/agents/cv_role` | TBD | pending_configuration |
| 5 | `agent_05` | New Employee | `new_employee` | New Employee | `/agents/new_employee` | TBD | pending_configuration |
| 6 | `agent_06` | Meeting | `meeting` | Meeting | `/agents/meeting` | TBD | pending_configuration |

**Rules:** internal IDs are stable and must not change; directory names are organizational (not Python module names); `agent_type` is `None`/TBD until the owner framework is supplied; do not register duplicates; keep the class registration and the catalog slot in sync.

## 2. Per-slot metadata fields
`slot_number, agent_id, name, directory, display_name, route, agent_type, description, capabilities[], status, implementation_status, registration_status, input_schema{}, output_schema{}, permission_requirements[], execution_interface="orchestrator_dispatch"`.

## 3. Two registries (must stay in sync)
1. **Slot registry** — `AgentRegistry` (from `catalog.get_catalog()`).
2. **Class registry** — `BaseAgent._REGISTERED_AGENTS` (`agent_id → subclass` via `__init_subclass__`).

The graph resolves the class via `BaseAgent.get_registered(agent_id)`; the API reads metadata from `AgentRegistry`. When implementing an agent, update **both**.

## 4. Registry API
`list_agents()`, `get_agent(agent_id)`, `get_agent_ids()`, `agent_count()`, `ready_count()`, `is_registered(agent_id)`, `update_agent_status(...)`. Singleton `get_agent_registry()`.

## 5. Per-agent documentation
Each agent's functional source of truth: `agents/<directory>/README.md`. Technical rulebook: `agents/<directory>/AGENT_INFORMATION_AND_RESTRICTIONS.md`. Executable code: `backend/app/agents/agent_0N/`.

## 6. Registration flow
`AgentRegistry.initialize()` loads six catalog slots at startup · agent subclass auto-registers · graph adds one node per slot · tasks route via conditional edges to `agent_{agent_id}`.

## 7. Status vocabulary
`registered` · `pending_configuration` · `ready` · `failed` · `unavailable`.

## 8. Names & responsibilities
Business responsibilities and agent types are **TBD — Project Owner Input Required** (master prompt §13). Do not invent.