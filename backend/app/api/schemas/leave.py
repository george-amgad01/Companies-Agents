"""Request schemas for the Agent 02 leave API."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


class _DateRange(BaseModel):
    start_date: str
    end_date: str

    @field_validator("start_date", "end_date")
    @classmethod
    def _date(cls, value: str) -> str:
        try:
            date.fromisoformat(str(value))
        except ValueError as exc:
            raise ValueError("expected ISO YYYY-MM-DD date") from exc
        return str(value)


class LeaveSubmitRequest(_DateRange):
    leave_type: str = "annual"
    reason: Optional[str] = None
    employee_id: Optional[str] = None
    conversation_id: Optional[str] = None
    idempotency_key: Optional[str] = None


class LeaveCancelRequest(BaseModel):
    reason: Optional[str] = "Employee cancellation"
    idempotency_key: Optional[str] = None


class LeaveModifyRequest(_DateRange):
    idempotency_key: Optional[str] = None


class AlternativeResponse(BaseModel):
    accept: bool
    idempotency_key: Optional[str] = None


class AppealRequest(BaseModel):
    reason: str = Field(min_length=1)
    idempotency_key: Optional[str] = None


class ReviewDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    reason: str = Field(min_length=1)
    idempotency_key: Optional[str] = None


class PolicyVersionRequest(BaseModel):
    type_code: str
    version: str
    effective_from: str
    rules: dict[str, Any] = Field(default_factory=dict)
    accrual_mode: str = "monthly"
    effective_to: Optional[str] = None
    source: str = "unapproved"
    approved: bool = False


class ConflictSettingsRequest(BaseModel):
    version: str
    weights: dict[str, Any] = Field(default_factory=dict)
    window_minutes: int = 15
    deterministic_fallback_allowed: bool = False
    approved: bool = False
    approved_by: Optional[str] = None


class AutonomyRequest(BaseModel):
    mode: str
    kill_switch: Optional[str] = None
