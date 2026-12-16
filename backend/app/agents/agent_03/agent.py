"""Agent 03 implementation — reserved placeholder.

This agent slot is registered in the central orchestrator but has no
specialized implementation yet. The project owner will supply the
authoritative specification for Agent 03. Until then, execute() returns
a truthful pending_configuration result and never fabricates success.
"""

from __future__ import annotations

from typing import Any, Dict

from app.agents.base.base_agent import BaseAgent


class Agent03(BaseAgent):
    """Reserved Agent 03 awaiting project owner specification."""

    agent_id = "agent_03"
    name = "Customer Complaints"
    description = (
        "Customer Complaints specialist agent. Business responsibility, capabilities, "
        "and tools are to be supplied by the project owner."
    )
    agent_type = None
    status = "registered"
    implementation_status = "pending_configuration"
    registration_status = "registered"
    capabilities: list[str] = []
    input_schema: Dict[str, Any] = {}
    output_schema: Dict[str, Any] = {}
    permission_requirements: list[str] = []
    execution_interface = "orchestrator_dispatch"

    def validate_input(self, input: Dict[str, Any]) -> bool:
        return isinstance(input, dict)

    def execute(self, input: Dict[str, Any]) -> Dict[str, Any]:
        if not self.validate_input(input):
            return self.report_error(ValueError("Invalid input: expected a JSON object"))
        return {
            "agent_id": self.agent_id,
            "result": "pending_configuration",
            "message": (
                "Agent 03 is registered but has no specialized implementation yet. "
                "Awaiting project owner specification."
            ),
            "implemented": False,
            "input_received": input,
        }

