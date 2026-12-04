"""Central agent registry managing the six agent slots.

Slot metadata is sourced from the authoritative catalog in
``app.agents.catalog`` (single source of truth). Internal IDs ``agent_01`` …
``agent_06`` are stable. Directory names are organizational only.
"""

from __future__ import annotations

from typing import Any, Optional

from app.core.logging import get_logger
from app.core.exceptions import AgentNotFoundError
from app.agents.catalog import get_catalog, get_entry

logger = get_logger(__name__)

# Backwards-compatible alias. Populated from the authoritative catalog.
AGENT_SLOTS = get_catalog()


class AgentRegistry:
    """In-memory registry of the six agent slots.

    Agents register themselves here. The orchestrator dispatches tasks
    only to agents present in this registry.
    """

    def __init__(self) -> None:
        self._agents: dict[str, dict[str, Any]] = {}
        self._initialized = False

    def initialize(self) -> None:
        """Register the six reserved agent slots from the catalog."""
        self._agents = {}
        for slot in get_catalog():
            self._agents[slot["agent_id"]] = dict(slot)
        self._initialized = True
        logger.info("Agent registry initialized with %d agent slots", len(self._agents))

    def list_agents(self) -> list[dict[str, Any]]:
        """Return all registered agents."""
        if not self._initialized:
            self.initialize()
        return list(self._agents.values())

    def get_agent(self, agent_id: str) -> Optional[dict[str, Any]]:
        """Return a single agent by ID, or None if not registered."""
        if not self._initialized:
            self.initialize()
        return self._agents.get(agent_id)

    def get_agent_ids(self) -> list[str]:
        if not self._initialized:
            self.initialize()
        return list(self._agents.keys())

    def agent_count(self) -> int:
        if not self._initialized:
            self.initialize()
        return len(self._agents)

    def ready_count(self) -> int:
        if not self._initialized:
            self.initialize()
        return sum(
            1
            for a in self._agents.values()
            if a.get("implementation_status") == "ready"
        )

    def is_registered(self, agent_id: str) -> bool:
        if not self._initialized:
            self.initialize()
        return agent_id in self._agents

    def update_agent_status(
        self, agent_id: str, status: str, implementation_status: Optional[str] = None
    ) -> None:
        if not self._initialized:
            self.initialize()
        if agent_id not in self._agents:
            raise AgentNotFoundError(agent_id)
        self._agents[agent_id]["status"] = status
        if implementation_status is not None:
            self._agents[agent_id]["implementation_status"] = implementation_status


_registry: Optional[AgentRegistry] = None


def get_agent_registry() -> AgentRegistry:
    global _registry
    if _registry is None:
        _registry = AgentRegistry()
        _registry.initialize()
    return _registry