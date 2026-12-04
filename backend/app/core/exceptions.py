"""Application exceptions."""

from __future__ import annotations

from typing import Any, Optional


class CompanyAgentError(Exception):
    """Base exception for the Company Agent platform."""

    def __init__(
        self,
        message: str,
        code: str = "internal_error",
        status_code: int = 500,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}


class ConfigurationError(CompanyAgentError):
    """Raised when required configuration is missing or invalid."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="configuration_error",
            status_code=500,
            details=details,
        )


class AgentNotFoundError(CompanyAgentError):
    """Raised when a requested agent is not registered."""

    def __init__(self, agent_id: str):
        super().__init__(
            message=f"Agent not found: {agent_id}",
            code="agent_not_found",
            status_code=404,
            details={"agent_id": agent_id},
        )


class AgentNotReadyError(CompanyAgentError):
    """Raised when an agent is registered but not ready for execution."""

    def __init__(self, agent_id: str, status: str):
        super().__init__(
            message=f"Agent not ready: {agent_id} (status={status})",
            code="agent_not_ready",
            status_code=409,
            details={"agent_id": agent_id, "status": status},
        )


class TaskNotFoundError(CompanyAgentError):
    """Raised when a requested task does not exist."""

    def __init__(self, task_id: str):
        super().__init__(
            message=f"Task not found: {task_id}",
            code="task_not_found",
            status_code=404,
            details={"task_id": task_id},
        )


class ValidationError(CompanyAgentError):
    """Raised when task input validation fails."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None):
        super().__init__(
            message=message,
            code="validation_error",
            status_code=400,
            details=details,
        )


class IntegrationUnavailableError(CompanyAgentError):
    """Raised when an external integration is unavailable."""

    def __init__(self, integration: str, details: Optional[dict[str, Any]] = None):
        super().__init__(
            message=f"Integration unavailable: {integration}",
            code="integration_unavailable",
            status_code=503,
            details={"integration": integration, **(details or {})},
        )
