"""Deterministic leave policy and eligibility validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional

from app.agents.agent_02.calendar import WorkCalendarService
from app.agents.agent_02.config import get_leave_config
from app.repositories.leave_repository import LeaveRepository, get_leave_repository


@dataclass
class PolicyValidation:
    ok: bool
    code: str
    message: str
    policy_version_id: Optional[str] = None
    working_days: float = 0.0
    rules: dict[str, Any] = field(default_factory=dict)


class PolicyEngine:
    def __init__(self, repository: Optional[LeaveRepository] = None) -> None:
        self.repository = repository or get_leave_repository()

    def effective_policy(self, type_code: str, on_date: date):
        return self.repository.get_policy(type_code, on_date)

    def validate(
        self,
        employee: Any,
        type_code: str,
        start: date,
        end: date,
        *,
        calendar: Optional[WorkCalendarService] = None,
    ) -> PolicyValidation:
        policy = self.effective_policy(type_code, start)
        if policy is None:
            return PolicyValidation(
                False,
                "configuration_required",
                "No approved, effective leave policy exists for this leave type.",
            )
        rules = dict(policy.rules or {})
        calendar = calendar or WorkCalendarService(
            self.repository.get_holidays(start, end)
        )
        duration = calendar.duration(start, end, rules.get("weekmask"))
        if duration <= 0:
            return PolicyValidation(
                False,
                "invalid_duration",
                "The requested range contains no working days.",
                policy.id,
                0.0,
                rules,
            )
        max_days = rules.get("max_days_per_request")
        if max_days is not None:
            try:
                if duration > float(max_days):
                    return PolicyValidation(
                        False,
                        "max_days_exceeded",
                        "Requested duration exceeds the configured maximum.",
                        policy.id,
                        duration,
                        rules,
                    )
            except (TypeError, ValueError):
                return PolicyValidation(
                    False,
                    "configuration_invalid",
                    "Configured maximum days is invalid.",
                    policy.id,
                    duration,
                    rules,
                )
        if rules.get("half_day_enabled") is not True and duration % 1 != 0:
            return PolicyValidation(
                False,
                "half_day_not_supported",
                "Partial-day leave is not enabled by policy.",
                policy.id,
                duration,
                rules,
            )
        if employee is None:
            return PolicyValidation(
                False, "employee_not_found", "Employee record is unavailable.", policy.id, duration, rules
            )
        if str(getattr(employee, "employment_status", "active")).lower() not in {
            "active",
            "employed",
        }:
            return PolicyValidation(
                False,
                "employee_ineligible",
                "Employee employment status is not eligible for leave.",
                policy.id,
                duration,
                rules,
            )
        min_tenure_days = rules.get("min_tenure_days")
        if min_tenure_days is not None and employee.hire_date:
            if (start - employee.hire_date).days < float(min_tenure_days):
                return PolicyValidation(
                    False,
                    "tenure_requirement",
                    "Employee has not met the configured service requirement.",
                    policy.id,
                    duration,
                    rules,
                )
        notice_days = rules.get("notice_days")
        if notice_days is not None:
            # Server clock is authoritative; a request for already-started
            # leave is treated as an exception requiring human review.
            if start <= date.today():
                return PolicyValidation(
                    False,
                    "notice_period",
                    "Leave starting today or in the past requires human review.",
                    policy.id,
                    duration,
                    rules,
                )
        if rules.get("auto_approve_enabled") is not True:
            return PolicyValidation(
                False,
                "human_review_required",
                "Policy does not enable autonomous approval for this leave type.",
                policy.id,
                duration,
                rules,
            )
        if rules.get("sensitive") is True:
            return PolicyValidation(
                False,
                "sensitive_leave",
                "Sensitive leave categories require authorized human review.",
                policy.id,
                duration,
                rules,
            )
        return PolicyValidation(
            True, "ok", "Policy validation passed.", policy.id, duration, rules
        )


def accrual_grant_days(policy_rules: dict[str, Any], months_of_service: int) -> float:
    """Compute a grant from approved configuration (no invented company values)."""
    mode = policy_rules.get("accrual_mode", "monthly")
    if mode == "annual_upfront":
        return float(policy_rules.get("annual_entitlement_days", 0))
    monthly = float(policy_rules.get("monthly_accrual_days", 0))
    return round(monthly * max(0, months_of_service), 2)
