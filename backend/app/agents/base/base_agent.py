"""Shared base agent contract that every specialized agent must implement.

All agents communicate with the central orchestrator through this
interface. Agents must not initialize competing orchestrators or
bypass the central registry.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional, Dict
import importlib
import logging

logger = logging.getLogger(__name__)

# Registry of agent_id -> agent class, populated by specialized agents.
_REGISTERED_AGENTS: dict[str, type["BaseAgent"]] = {}


class BaseAgent(ABC):
    """Abstract base class for all Company Agent specialists."""

    agent_id: str = ""
    name: str = "Base Agent"
    description: str = "Base agent placeholder."
    capabilities: list[str] = []
    status: str = "registered"
    implementation_status: str = "pending_configuration"
    registration_status: str = "registered"
    input_schema: dict[str, Any] = {}
    output_schema: dict[str, Any] = {}
    permission_requirements: list[str] = []
    execution_interface: str = "orchestrator_dispatch"

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        # Auto-register specialized agents by agent_id when defined.
        if getattr(cls, "agent_id", None):
            _REGISTERED_AGENTS[cls.agent_id] = cls
            logger.info("Registered agent %s (%s)", cls.agent_id, cls.name)

    @classmethod
    def get_registered(cls, agent_id: str) -> Optional[type["BaseAgent"]]:
        return _REGISTERED_AGENTS.get(agent_id)

    @classmethod
    def list_registered(cls) -> dict[str, type["BaseAgent"]]:
        return dict(_REGISTERED_AGENTS)

    @abstractmethod
    def execute(self, input: dict[str, Any]) -> dict[str, Any]:
        """Execute the agent's work with the given input.

        Must return a structured output dict. Must not fabricate
        successful results when the agent is not ready.
        """
        raise NotImplementedError

    def execute_with_context(
        self, input: dict[str, Any], context: Optional[dict[str, Any]] = None
    ) -> dict[str, Any]:
        """Execute with optional authenticated platform context.

        Default delegation keeps every existing agent contract intact: agents
        that only implement ``execute(input)`` need no change. Agents that need
        actor identity (Agent 02) override this method. The context is supplied
        by the platform from an authenticated principal, never from user input.
        """
        return self.execute(input)

    def validate_input(self, input: dict[str, Any]) -> bool:
        """Validate input against the agent's input schema. Default: accept any dict."""
        return isinstance(input, dict)

    def metadata(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "description": self.description,
            "capabilities": self.capabilities,
            "status": self.status,
            "implementation_status": self.implementation_status,
            "registration_status": self.registration_status,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "permission_requirements": self.permission_requirements,
            "execution_interface": self.execution_interface,
        }

    def report_error(self, error: Exception) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "result": "error",
            "message": str(error),
            "error": True,
        }

    def status_report(self) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "status": self.status,
            "implementation_status": self.implementation_status,
            "registration_status": self.registration_status,
            "available": self.implementation_status == "ready",
        }


class PlaceholderAgent(BaseAgent):
    """Placeholder agent returned when no specialized implementation exists.

    Reports pending_configuration truthfully. Never fabricates success.
    """

    agent_id = "placeholder"
    name = "Placeholder Agent"
    description = "Placeholder for an agent awaiting project owner specification."
    implementation_status = "pending_configuration"
    status = "registered"

    def execute(self, input: dict[str, Any]) -> dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "result": "pending_configuration",
            "message": (
                "This agent slot is registered but has no specialized "
                "implementation yet. Awaiting project owner specification."
            ),
            "implemented": False,
        }
