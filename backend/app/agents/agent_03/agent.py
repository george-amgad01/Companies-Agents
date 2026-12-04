"""Agent 03 (Customer Complaints) implementation following the BaseAgent contract.

Integrates with the central orchestrator via ``BaseAgent`` auto-registration.
All business rules are deterministic and configurable via ``ComplaintsConfig``
in ``tools.py``; no LLM / Kilo Gateway calls are made in Phase 1.

Privacy & Safety:
  - Never logs complaint content, customer names, or customer contacts.
  - Invalid inputs return ``self.report_error(...)`` without raising to the
    orchestrator and without echoing sensitive input text.
  - ``implementation_status`` stays ``"pending_configuration"`` until full
    verification and shared-registry sign-off are completed.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from pydantic import ValidationError

from app.agents.agent_03.schemas import (
    Agent03Input,
    Agent03Output,
    ComplaintsConfig,
    format_validation_error,
)
from app.agents.agent_03.tools import (
    DEFAULT_COMPLAINTS_CONFIG,
    record_escalation_approval,
    submit_complaint,
    transition_complaint_status,
)
from app.agents.base.base_agent import BaseAgent
from app.core.logging import get_logger

logger = get_logger(__name__)


class Agent03(BaseAgent):
    """Customer Complaints specialist agent."""

    agent_id = "agent_03"
    name = "Customer Complaints"
    description = (
        "Customer Complaints specialist agent for deterministic complaint "
        "classification, priority detection, department routing, status lifecycle "
        "tracking, and human-gated escalation recommendations."
    )
    agent_type = None
    status = "registered"
    implementation_status = "pending_configuration"
    registration_status = "registered"
    capabilities = [
        "complaint_classification",
        "priority_detection",
        "department_routing",
        "status_lifecycle",
        "escalation_recommendation",
    ]
    input_schema: Dict[str, Any] = Agent03Input.model_json_schema()
    output_schema: Dict[str, Any] = Agent03Output.model_json_schema()
    permission_requirements = [
        "complaints:read",
        "complaints:classify",
        "complaints:prioritize",
        "complaints:write_status",
        "complaints:approve_escalation",
    ]
    execution_interface = "orchestrator_dispatch"

    def __init__(self, config: Optional[ComplaintsConfig] = None) -> None:
        self._config: ComplaintsConfig = config or DEFAULT_COMPLAINTS_CONFIG
        self._last_validation_error: Optional[str] = None

    def validate_input(self, input: Dict[str, Any]) -> bool:
        """Validate ``input`` against ``Agent03Input`` without echoing PII."""
        if not isinstance(input, dict):
            self._last_validation_error = "Invalid input: expected a JSON object."
            return False

        try:
            Agent03Input.model_validate(input)
        except ValidationError as exc:
            self._last_validation_error = (
                f"Invalid complaint input: {format_validation_error(exc)}"
            )
            return False

        self._last_validation_error = None
        return True

    def execute(self, input: Dict[str, Any]) -> Dict[str, Any]:
        """Execute complaint submission, status transition, or approval recording."""
        if not self.validate_input(input):
            return self.report_error(
                ValueError(self._last_validation_error or "Invalid complaint input.")
            )

        try:
            validated = Agent03Input.model_validate(input)
            if validated.action == "submit":
                result = submit_complaint(validated, config=self._config)
            elif validated.action == "transition_status":
                result = transition_complaint_status(
                    complaint_id=validated.complaint_id or "",
                    target_status=validated.target_status,  # type: ignore[arg-type]
                    actor=validated.actor or "operator",
                    note=validated.note,
                    config=self._config,
                )
            elif validated.action == "record_approval":
                result = record_escalation_approval(
                    complaint_id=validated.complaint_id or "",
                    approved_by=validated.approved_by or "",
                    decision=validated.decision,  # type: ignore[arg-type]
                    note=validated.note,
                    config=self._config,
                )
            else:  # pragma: no cover - guarded by schema Literal
                return self.report_error(ValueError("Unsupported complaint action."))

            result["implemented"] = self.implementation_status == "ready"
            return result
        except ValueError as exc:
            logger.warning("Agent 03 rejected request: %s", exc)
            return self.report_error(exc)
        except Exception:  # pragma: no cover - defensive
            logger.error("Agent 03 encountered an unexpected internal error")
            return self.report_error(
                RuntimeError("Unable to process complaint request due to an internal error.")
            )
