"""Central orchestrator — LangGraph-powered workflow execution engine."""

from __future__ import annotations

from typing import Any, Optional
import uuid
import time

from app.orchestration.state import AgentState
from app.core.logging import get_logger
from app.core.exceptions import AgentNotFoundError, AgentNotReadyError, ValidationError
from app.orchestration.agent_registry import get_agent_registry
from app.orchestration.graph_builder import build_graph

logger = get_logger(__name__)

# In-memory task store (replaced by PostgreSQL-backed repository in later phases).
_task_store: dict[str, dict[str, Any]] = {}

# Mapping from agent_id to keys whose values must be redacted before storing
# task records, metadata, or history. Kept per-agent so redacting a key for
# one agent (e.g. "message" for agent_03) never hides inputs of other agents.
SENSITIVE_INPUT_KEYS_BY_AGENT: dict[str, frozenset[str]] = {
    "agent_03": frozenset(
        {"message", "customer_name", "customer_contact", "subject", "attachments"}
    ),
    "agent_04": frozenset({"cv_text", "cv_file_base64"}),
}


def _redact_sensitive_fields(
    value: Any, sensitive_keys: frozenset[str] = frozenset()
) -> Any:
    """Recursively replace sensitive key values with a short length placeholder."""
    if not sensitive_keys:
        return value
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            if key in sensitive_keys:
                redacted[key] = (
                    f"[redacted: {len(item)} chars]"
                    if isinstance(item, str)
                    else "[redacted]"
                )
            else:
                redacted[key] = _redact_sensitive_fields(item, sensitive_keys)
        return redacted
    if isinstance(value, list):
        return [_redact_sensitive_fields(item, sensitive_keys) for item in value]
    return value


class CentralOrchestrator:
    """Central orchestrator coordinating all six registered agents.

    Responsibilities:
      - Receive and validate tasks.
      - Route to the correct agent via LangGraph.
      - Track task status and history.
      - Expose health and status for the frontend and operators.
    """

    def __init__(self) -> None:
        # Import agent modules first so BaseAgent registration happens before
        # the graph binds each agent slot to its implementation.
        from app.agents import load_agent_implementations

        load_agent_implementations()
        self._graph = build_graph()
        self._initialized = True
        logger.info("Central orchestrator initialized")

    def submit_task(
        self,
        agent_id: str,
        input: Optional[dict[str, Any]] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Submit a task for execution by the target agent."""
        if not agent_id:
            raise ValidationError("agent_id is required")

        registry = get_agent_registry()
        if not registry.is_registered(agent_id):
            raise AgentNotFoundError(agent_id)

        agent = registry.get_agent(agent_id)
        impl_status = agent.get("implementation_status", "pending_configuration")
        if impl_status != "ready":
            # Still allow submission; the orchestrator will return
            # pending_configuration truthfully rather than fabricating
            # a result.
            pass

        task_id = f"task_{uuid.uuid4().hex[:12]}"
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        raw_input = input or {}
        raw_metadata = metadata or {}
        sensitive_keys = SENSITIVE_INPUT_KEYS_BY_AGENT.get(agent_id, frozenset())

        task_record: dict[str, Any] = {
            "task_id": task_id,
            "agent_id": agent_id,
            "status": "submitted",
            "input": _redact_sensitive_fields(raw_input, sensitive_keys),
            "output": None,
            "error": None,
            "metadata": _redact_sensitive_fields(raw_metadata, sensitive_keys),
            "created_at": now,
            "updated_at": now,
            "history": [{"step": "submitted", "status": "submitted", "at": now}],
        }
        _task_store[task_id] = task_record

        # Execute through the LangGraph graph with the full unredacted input.
        initial_state: AgentState = {
            "task_id": task_id,
            "agent_id": agent_id,
            "input": raw_input,
            "output": None,
            "status": "submitted",
            "error": None,
            "metadata": raw_metadata,
            "history": [],
            "current_step": "submitted",
            "permission_checked": False,
            "registration_checked": False,
        }

        try:
            result_state = self._graph.invoke(initial_state)  # type: ignore[attr-defined]
            task_record["status"] = result_state.get("status", "completed")
            task_record["output"] = result_state.get("output")
            task_record["error"] = result_state.get("error")
            task_record["history"] = _redact_sensitive_fields(
                result_state.get("history", task_record["history"]), sensitive_keys
            )
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Task execution failed for %s", task_id)
            task_record["status"] = "failed"
            task_record["error"] = str(exc)

        task_record["updated_at"] = time.strftime(
            "%Y-%m-%dT%H:%M:%SZ", time.gmtime()
        )
        _task_store[task_id] = task_record
        return self._task_response(task_record)

    def get_task(self, task_id: str) -> Optional[dict[str, Any]]:
        return _task_store.get(task_id)

    def list_tasks(self) -> list[dict[str, Any]]:
        return list(_task_store.values())

    def status(self) -> dict[str, Any]:
        registry = get_agent_registry()
        return {
            "initialized": self._initialized,
            "graph_compiled": self._graph is not None,
            "agents_registered": registry.agent_count(),
            "agents_ready": registry.ready_count(),
        }

    def health_check(self) -> dict[str, Any]:
        registry = get_agent_registry()
        agents = registry.list_agents()
        ready = sum(1 for a in agents if a.get("implementation_status") == "ready")
        kilo_status = "not_configured"
        try:
            from app.integrations.kilo_gateway import get_kilo_client

            kilo_status = (
                "configured" if get_kilo_client().is_configured() else "not_configured"
            )
        except Exception:  # pragma: no cover - defensive
            kilo_status = "error"

        database_status = "not_configured"
        try:
            from app.repositories.email_repository import get_email_repository

            database = get_email_repository().status()
            if database.get("reachable"):
                database_status = f"{database['dialect']}:ready"
        except Exception:  # pragma: no cover - defensive
            database_status = "error"

        return {
            "success": True,
            "status": "healthy",
            "orchestrator": "operational",
            "agents_registered": registry.agent_count(),
            "agents_ready": ready,
            "kilo_gateway": kilo_status,
            "database": database_status,
            "redis": "not_configured",
            "version": "1.0.0-foundation",
        }

    def _task_response(self, task_record: dict[str, Any]) -> dict[str, Any]:
        return {
            "task_id": task_record["task_id"],
            "agent_id": task_record["agent_id"],
            "status": task_record["status"],
            "output": task_record.get("output"),
            "error": task_record.get("error"),
        }


_orchestrator: Optional[CentralOrchestrator] = None


def get_orchestrator() -> CentralOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = CentralOrchestrator()
    return _orchestrator
