"""Decision-level mapping and deterministic validation."""

from __future__ import annotations

from typing import Any, Optional

from app.agents.agent_02.conflict import ConflictResolutionEngine
from app.agents.agent_02.policy import PolicyValidation
from app.agents.agent_02.schemas import CandidateView


HARD_REJECTION_CODES = frozenset(
    {
        "invalid_duration",
        "max_days_exceeded",
        "half_day_not_supported",
        "employee_ineligible",
        "tenure_requirement",
        "configuration_invalid",
        "employee_not_found",
    }
)


class DecisionEngine:
    def classify(
        self,
        policy: PolicyValidation,
        balance: dict[str, Any],
        coverage: dict[str, Any],
        required_days: float,
        _config: dict[str, Any],
        *,
        missing_fields: Optional[list[str]] = None,
    ) -> tuple[str, str]:
        if missing_fields:
            return "needs_information", "Required leave information is missing."
        if not policy.ok:
            if policy.code in HARD_REJECTION_CODES:
                return "rejected", policy.message
            return "human_review", policy.message
        if balance["available"] + 1e-9 < required_days:
            return "needs_information", "Insufficient authoritative leave balance."
        if not coverage.get("configured", False):
            return "human_review", coverage.get(
                "reason", "Team coverage configuration is unavailable."
            )
        if coverage.get("conflict"):
            return "conflict", coverage.get("reason", "Operational coverage conflict.")
        return "autonomous_approval", "All configured conditions are satisfied."


class DecisionValidator:
    def __init__(self) -> None:
        self.conflict = ConflictResolutionEngine()

    def validate(
        self,
        level: str,
        policy: PolicyValidation,
        balance: dict[str, Any],
        coverage: dict[str, Any],
        required_days: float,
        candidates: Optional[list[CandidateView]] = None,
        selected_candidate_id: Optional[str] = None,
    ) -> dict[str, Any]:
        checks: list[dict[str, Any]] = []

        def check(name: str, ok: bool, message: str) -> None:
            checks.append({"check": name, "ok": bool(ok), "message": message})

        check("policy_effective", policy.ok, policy.message)
        check("policy_version_present", bool(policy.policy_version_id), "Policy version missing")
        check("balance_sufficient", balance["available"] + 1e-9 >= required_days, "Insufficient balance")
        check("non_negative_balance", balance["available"] >= -1e-9, "Negative balance")
        check("coverage_configured", bool(coverage.get("configured")), "Coverage not configured")
        if level == "conflict":
            check(
                "ai_candidate_in_feasible_set",
                bool(selected_candidate_id)
                and self.conflict.validate_selection(
                    str(selected_candidate_id), candidates or []
                ),
                "AI selection was not a feasible candidate",
            )
        ok = all(item["ok"] for item in checks)
        return {
            "ok": ok,
            "checks": checks,
            "code": "validated" if ok else "validation_failed",
        }
