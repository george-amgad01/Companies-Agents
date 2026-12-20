"""Pydantic contracts for Agent 02 (Leave Management).

All model output is validated here. Business facts (employee, balance, policy,
coverage) are never accepted from a model; only draft extraction and a bounded
candidate selection are.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

LeaveAction = Literal[
    "request",
    "status",
    "balance",
    "cancel",
    "modify",
    "respond_alternative",
    "appeal",
    "review_decision",
    "configure",
]


class LeaveRequestInput(BaseModel):
    """Input accepted by ``Agent02.execute``.

    ``extra='allow'`` is intentional: the platform passes its own context
    keys separately, and Agent 02 is the only consumer of this schema. Other
    agents keep ``extra='forbid'`` and are unaffected.
    """

    model_config = ConfigDict(extra="allow", str_strip_whitespace=True)

    action: LeaveAction = "request"
    message: Optional[str] = None
    employee_id: Optional[str] = None
    leave_type: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    reason: Optional[str] = None
    conversation_id: Optional[str] = None
    request_id: Optional[str] = None
    alternative_date: Optional[str] = None
    accept_alternative: Optional[bool] = None
    appeal_reason: Optional[str] = None
    decision: Optional[Literal["approve", "reject"]] = None
    reviewer_note: Optional[str] = None
    idempotency_key: Optional[str] = None

    @field_validator("start_date", "end_date", "alternative_date")
    @classmethod
    def _valid_date(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not str(value).strip():
            return None
        try:
            date.fromisoformat(str(value).strip())
        except ValueError as exc:
            raise ValueError("date must be an ISO-8601 YYYY-MM-DD value") from exc
        return str(value).strip()

    @model_validator(mode="after")
    def _end_after_start(self) -> "LeaveRequestInput":
        if self.start_date and self.end_date:
            if date.fromisoformat(self.end_date) < date.fromisoformat(self.start_date):
                raise ValueError("end_date must not be before start_date")
        return self


class DraftExtraction(BaseModel):
    """Untrusted natural-language extraction produced by the LLM."""

    model_config = ConfigDict(extra="ignore")

    intent: str = "leave_request"
    leave_type: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    missing_fields: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)

    @field_validator("start_date", "end_date")
    @classmethod
    def _valid_date(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not str(value).strip():
            return None
        try:
            date.fromisoformat(str(value).strip())
        except ValueError:
            return None
        return str(value).strip()


class CandidateView(BaseModel):
    """Non-PII candidate facts supplied to the LLM for bounded selection."""

    candidate_id: str
    employee_ref: str
    requested_start: str
    requested_end: str
    deterministic_score: float
    reasons: list[str] = Field(default_factory=list)


class ConflictSelection(BaseModel):
    """Structured LLM output for conflict selection."""

    model_config = ConfigDict(extra="ignore")

    selected_candidate_id: str
    explanation: str = Field(default="", max_length=2000)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class LeaveDecisionOutput(BaseModel):
    """Stable structured result returned by the agent."""

    agent_id: str = "agent_02"
    result: str
    action: str
    status: str
    request_id: Optional[str] = None
    decision_level: Optional[str] = None
    explanation: Optional[str] = None
    policy_version: Optional[str] = None
    data: dict[str, Any] = Field(default_factory=dict)
    implemented: bool = True


class ValidationIssue(BaseModel):
    code: str
    message: str


def safe_validation_message(exc: ValidationError) -> str:
    """Format a Pydantic error without echoing raw employee content."""
    parts: list[str] = []
    for error in exc.errors()[:5]:
        location = ".".join(str(part) for part in error.get("loc", ()))
        message = error.get("msg", "invalid value")
        parts.append(f"{location}: {message}" if location else message)
    return "; ".join(parts) or "Invalid leave request input"
