"""Test-only fixtures for Agent 02.

All policy values here are clearly labelled TEST_FIXTURE and are NOT approved
company policy.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

from app.models.leave import (
    LeaveCompanyHoliday,
    LeaveCoverageRule,
    LeaveEmployee,
    LeaveLedger,
    LeavePolicyVersion,
    LeaveTeam,
    LeaveType,
)
from app.repositories.leave_repository import LeaveRepository, reset_leave_repository

TEST_POLICY_RULES = {
    "weekmask": ["mon", "tue", "wed", "thu", "fri"],
    "auto_approve_enabled": True,
    "max_days_per_request": 10,
    "notice_days": 0,
    "accrual_mode": "monthly",
    "monthly_accrual_days": 2,
    "source": "TEST_FIXTURE",
}


def seeded_repository(path: Path, *, mode: str = "controlled") -> LeaveRepository:
    url = f"sqlite:///{path.as_posix()}"
    repo = LeaveRepository(database_url=url)
    repo.init_schema()
    repo.set_config("autonomy_mode", mode, "test_harness")
    repo.set_config("autonomy_kill_switch", "off", "test_harness")

    with repo.session_scope() as session:
        session.add(LeaveTeam(team_id="team-a", name="Team A", lead_employee_id="mgr-1", source_system="TEST_FIXTURE"))
        for emp_id, team, role in [
            ("emp-1", "team-a", "developer"),
            ("emp-2", "team-a", "developer"),
            ("emp-3", "team-a", "developer"),
            ("mgr-1", "team-a", "manager"),
        ]:
            session.add(
                LeaveEmployee(
                    employee_id=emp_id,
                    team_id=team,
                    role_code=role,
                    employment_status="active",
                    hire_date=date(2020, 1, 1),
                    email=f"{emp_id}@example.test",
                    source_system="TEST_FIXTURE",
                )
            )
        session.add(
            LeaveType(code="annual", label="Annual leave (TEST_FIXTURE)", active=True)
        )
        session.add(
            LeavePolicyVersion(
                id="pol_test_annual",
                type_code="annual",
                version="v1",
                effective_from=date(2020, 1, 1),
                accrual_mode="monthly",
                rules=dict(TEST_POLICY_RULES),
                source="TEST_FIXTURE",
                approved_by="test_harness",
                approved=True,
            )
        )
        session.add(
            LeaveCoverageRule(
                team_id="team-a",
                min_coverage=2,
                critical_roles=[],
                effective_from=date(2020, 1, 1),
                source="TEST_FIXTURE",
                approved=True,
            )
        )
        # Deterministic test entitlement only; never an approved policy value.
        for emp_id in ("emp-1", "emp-2", "emp-3", "mgr-1"):
            session.add(
                LeaveLedger(
                    employee_id=emp_id,
                    type_code="annual",
                    entry_type="GRANT",
                    delta_available=10.0,
                    idempotency_key=f"grant:{emp_id}",
                    actor="test_harness",
                )
            )
        session.flush()

    from app.agents.agent_02.ledger import BalanceLedgerService

    for emp_id in ("emp-1", "emp-2", "emp-3", "mgr-1"):
        BalanceLedgerService(repo).reconcile(emp_id, "annual")
    return repo


def add_holiday(repo: LeaveRepository, holiday: date) -> None:
    with repo.session_scope() as session:
        session.add(
            LeaveCompanyHoliday(
                holiday_date=holiday, region="default", label="TEST_FIXTURE holiday"
            )
        )


def future_dates(days_ahead: int = 30) -> tuple[str, str]:
    start = date.today() + timedelta(days=days_ahead)
    while start.weekday() >= 5:
        start += timedelta(days=1)
    end = start + timedelta(days=1)
    return start.isoformat(), end.isoformat()


def dev_context(employee_id: str = "emp-1", roles: list[str] | None = None) -> dict[str, Any]:
    return {
        "actor_id": employee_id,
        "actor": employee_id,
        "roles": roles or ["employee"],
        "employee_id": employee_id,
        "team_id": "team-a",
        "principal_source": "test_dev_context",
    }
