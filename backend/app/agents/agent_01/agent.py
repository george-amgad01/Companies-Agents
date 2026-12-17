"""Agent 01 — Email Agent.

Summarises incoming email and ranks it by priority (CRITICAL / HIGH / MEDIUM /
LOW) with an explanation, then stores the result so the dashboard and API can
read it back. Business logic lives in ``service.py`` (workflow), ``llm.py``
(Kilo Gateway, structured JSON) and ``analyzer.py`` (deterministic fallback).

The agent never fabricates an analysis: when Kilo Gateway is not configured or
fails, the deterministic engine runs and the stored record says so in
``engine`` and ``llm_status``.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from pydantic import ValidationError

from app.agents.agent_01.schemas import EmailInput
from app.agents.agent_01.service import (
    SUPPORTED_ACTIONS,
    EmailAgentService,
    EmailNotFoundError,
)
from app.agents.base.base_agent import BaseAgent
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmailAgent(BaseAgent):
    """Email summarisation, priority classification and ranking."""

    agent_id = "agent_01"
    name = "Email"
    description = (
        "Reads incoming email, summarises it (subject, sender, summary, key "
        "points, deadlines, required action, reply needed) and ranks it by "
        "priority with an explanation and a confidence score."
    )
    agent_type = None
    status = "ready"
    implementation_status = "ready"
    registration_status = "registered"
    capabilities = [
        "email.summarize",
        "email.classify_priority",
        "email.rank",
        "email.extract_deadlines",
        "email.import",
        "email.store",
    ]
    input_schema: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": list(SUPPORTED_ACTIONS)},
            "email": {"type": "object", "description": "One email to import or analyse"},
            "emails": {"type": "array", "items": {"type": "object"}},
            "email_id": {"type": "string"},
            "priority": {"type": "string", "enum": ["CRITICAL", "HIGH", "MEDIUM", "LOW"]},
            "limit": {"type": "integer"},
            "force": {"type": "boolean"},
            "process": {"type": "boolean"},
        },
    }
    output_schema: Dict[str, Any] = {
        "type": "object",
        "properties": {
            "agent_id": {"type": "string"},
            "result": {"type": "string", "enum": ["success", "error", "validation_error"]},
            "action": {"type": "string"},
            "data": {"type": "object"},
            "implemented": {"type": "boolean"},
        },
    }
    permission_requirements = ["email:read", "email:analyze", "email:store"]
    execution_interface = "orchestrator_dispatch"

    def __init__(self, service: Optional[EmailAgentService] = None) -> None:
        self.service = service or EmailAgentService()

    def validate_input(self, input: Dict[str, Any]) -> bool:
        return isinstance(input, dict)

    # -- execution -----------------------------------------------------------
    def execute(self, input: Dict[str, Any]) -> Dict[str, Any]:
        if not self.validate_input(input):
            return self.report_error(ValueError("Invalid input: expected a JSON object"))

        action = self._resolve_action(input)
        try:
            data = self._dispatch(action, input)
        except EmailNotFoundError as exc:
            return self._error("email_not_found", f"Email not found: {exc}", action)
        except ValidationError as exc:
            return self._error("validation_error", _validation_message(exc), action)
        except ValueError as exc:
            return self._error("validation_error", str(exc), action)
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Email Agent action %s failed", action)
            return self._error("internal_error", f"{exc.__class__.__name__}: {exc}", action)

        return {
            "agent_id": self.agent_id,
            "result": "success",
            "action": action,
            "implemented": True,
            "data": data,
        }

    def _resolve_action(self, input: Dict[str, Any]) -> str:
        requested = input.get("action")
        if requested:
            return str(requested).strip().lower()
        if input.get("emails") or input.get("email"):
            return "process_email" if input.get("email") else "import_emails"
        return "status"

    def _dispatch(self, action: str, input: Dict[str, Any]) -> Any:
        if action not in SUPPORTED_ACTIONS:
            raise ValueError(
                f"Unknown action '{action}'. Supported actions: {', '.join(SUPPORTED_ACTIONS)}"
            )

        if action == "status":
            return self.service.status()
        if action == "stats":
            return self.service.stats()
        if action == "list_ranked":
            return {
                "emails": self.service.ranked_emails(
                    priority=input.get("priority"), limit=int(input.get("limit") or 50)
                )
            }
        if action == "get_email":
            return self.service.get_email(_require_email_id(input))
        if action == "import_emails":
            payloads = input.get("emails")
            if not payloads and input.get("email"):
                payloads = [input["email"]]
            if not isinstance(payloads, list) or not payloads:
                raise ValueError("Provide 'emails' (a list) or 'email' (one object) to import")
            result = self.service.import_emails(payloads)
            if input.get("process"):
                result["processed"] = [
                    self.service.process_email(email_id)["email"]["email_id"]
                    for email_id in result["imported"]
                ]
            return result
        if action == "process_email":
            if input.get("email_id"):
                return self.service.process_email(
                    _require_email_id(input), force=bool(input.get("force"))
                )
            if not input.get("email"):
                raise ValueError("Provide 'email_id' or 'email' to process")
            imported = self.service.import_emails([input["email"]])
            email_ids = imported["imported"] or imported["duplicates"]
            if not email_ids:
                raise ValueError(imported["rejected"][0]["message"])
            return self.service.process_email(email_ids[0], force=bool(input.get("force")))
        if action == "reprocess_email":
            return self.service.process_email(_require_email_id(input), force=True)
        if action == "process_pending":
            return self.service.process_pending(limit=int(input.get("limit") or 50))
        if action == "analyze_email":
            if not input.get("email"):
                raise ValueError("Provide 'email' to analyse")
            email = EmailInput(**input["email"])
            return self.service.analyze(email).model_dump(mode="json")
        if action == "load_samples":
            return self.service.load_samples(process=bool(input.get("process", True)))

        raise ValueError(f"Unsupported action: {action}")  # pragma: no cover - guarded above

    def _error(self, code: str, message: str, action: str) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "result": "error",
            "action": action,
            "error": True,
            "error_code": code,
            "message": message,
            "implemented": True,
        }


def _require_email_id(input: Dict[str, Any]) -> str:
    email_id = input.get("email_id")
    if not email_id or not str(email_id).strip():
        raise ValueError("'email_id' is required for this action")
    return str(email_id).strip()


def _validation_message(exc: ValidationError) -> str:
    first = exc.errors()[0]
    location = ".".join(str(part) for part in first.get("loc", ()))
    return f"{location}: {first.get('msg', 'invalid value')}".strip(": ")


# Backwards-compatible name used by earlier project scaffolding.
Agent01 = EmailAgent
