"""Task router determining which agent node handles a task."""

from __future__ import annotations

from typing import Any, Optional

from app.orchestration.state import AgentState
from app.core.logging import get_logger
from app.core.exceptions import AgentNotFoundError

logger = get_logger(__name__)


def route_to_agent(state: AgentState) -> str:
    """Conditional router: select the target agent node from state.

    Returns the node name to dispatch to, or the error node when the
    requested agent is not registered.
    """
    agent_id = state.get("agent_id")
    if not agent_id:
        logger.warning("Task has no agent_id; routing to error handler")
        return "error_handler"

    registry = __import__("app.orchestration.agent_registry", fromlist=["get_agent_registry"]).get_agent_registry()
    if not registry.is_registered(agent_id):
        logger.warning("Agent %s is not registered", agent_id)
        return "error_handler"

    return f"agent_{agent_id}"


def validate_agent_availability(state: AgentState) -> str:
    """Check that the target agent is registered and available.

    Returns the next node name. Unimplemented agents route to the
    placeholder handler which returns pending_configuration truthfully.
    """
    agent_id = state.get("agent_id")
    if not agent_id:
        return "error_handler"

    registry = __import__("app.orchestration.agent_registry", fromlist=["get_agent_registry"]).get_agent_registry()
    agent = registry.get_agent(agent_id)
    if agent is None:
        return "error_handler"

    impl_status = agent.get("implementation_status", "pending_configuration")
    if impl_status != "ready":
        # Agent exists but has no specialized implementation yet.
        return "placeholder_agent"

    return f"agent_{agent_id}"
