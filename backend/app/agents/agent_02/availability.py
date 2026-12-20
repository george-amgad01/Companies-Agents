"""Team availability and coverage validation."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from app.repositories.leave_repository import LeaveRepository, get_leave_repository


class TeamAvailabilityService:
    def __init__(self, repository: Optional[LeaveRepository] = None) -> None:
        self.repository = repository or get_leave_repository()

    def coverage(self, team_id: str, on_date: date):
        return self.repository.get_coverage_rule(team_id, on_date)

    def existing_absences(self, start: date, end: date) -> list[Any]:
        """Approved/in-progress reservations that overlap the requested range."""
        return self.repository.active_requests_for_range(start, end)

    def analyze(
        self,
        team_id: Optional[str],
        start: date,
        end: date,
        employee_id: str,
        working_days: list[date],
    ) -> dict[str, Any]:
        if not team_id:
            return {
                "team_id": None,
                "configured": False,
                "conflict": False,
                "reason": "Employee has no configured team; human review required.",
                "reserved_by_others": 0,
            }
        rule = self.coverage(team_id, start)
        if rule is None:
            return {
                "team_id": team_id,
                "configured": False,
                "conflict": False,
                "reason": "No approved coverage rule exists; human review required.",
                "reserved_by_others": 0,
            }
        overlapping = self.existing_absences(start, end)
        reserved_by_others = 0
        for request in overlapping:
            if request.employee_id == employee_id:
                continue
            reserved_by_others += 1
        team_size = self._team_size(team_id)
        remaining = team_size - reserved_by_others
        conflict = remaining < int(rule.min_coverage)
        return {
            "team_id": team_id,
            "configured": True,
            "conflict": conflict,
            "team_size": team_size,
            "min_coverage": int(rule.min_coverage),
            "reserved_by_others": reserved_by_others,
            "remaining": remaining,
            "reason": (
                "Coverage would fall below the configured minimum."
                if conflict
                else "Coverage requirement satisfied."
            ),
            "critical_roles": list(rule.critical_roles or []),
        }

    def _team_size(self, team_id: str) -> int:
        from sqlalchemy import select

        from app.models.leave import LeaveEmployee

        with self.repository.session_scope() as session:
            return len(
                list(
                    session.scalars(
                        select(LeaveEmployee).where(
                            LeaveEmployee.team_id == team_id,
                            LeaveEmployee.employment_status.in_(["active", "employed"]),
                        )
                    ).all()
                )
            )
