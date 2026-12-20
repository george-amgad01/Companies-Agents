"""Demo seed safety, idempotency and reset tests (isolated SQLite only)."""

from __future__ import annotations

import pytest

from app.config.settings import get_settings
from app.repositories.leave_repository import reset_leave_repository


@pytest.fixture()
def demo_env(monkeypatch, tmp_path):
    monkeypatch.setenv("AUTH_MODE", "development")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path.joinpath('demo.db').as_posix()}")
    monkeypatch.delenv("LEAVE_AGENT_DATABASE_URL", raising=False)
    get_settings.cache_clear()
    reset_leave_repository()
    from app.repositories import email_repository, meeting_repository

    monkeypatch.setattr(email_repository, "_repository", None)
    monkeypatch.setattr(meeting_repository, "_repository", None)
    yield tmp_path
    get_settings.cache_clear()
    reset_leave_repository()


def test_seed_is_idempotent(demo_env):
    from app.demo.seed import seed_all_demo_data

    first = seed_all_demo_data()
    second = seed_all_demo_data()
    assert first["leave"]["teams"] == 2
    assert first["leave"]["employees"] == 5
    assert first["leave"]["requests"] == 7
    assert second["leave"] == {}
    assert second["meeting"] == {"meetings": 0}
    assert second["email"]["new_emails"] == 0


def test_seed_refused_in_production(demo_env, monkeypatch):
    from app.core.exceptions import CompanyAgentError
    from app.demo.seed import seed_all_demo_data

    monkeypatch.setenv("AUTH_MODE", "production")
    get_settings.cache_clear()
    with pytest.raises(CompanyAgentError, match="production"):
        seed_all_demo_data()
    get_settings.cache_clear()


def test_demo_identities_match_authorization_model(demo_env):
    from app.core.auth import Principal
    from app.core.permissions import P_LEAVE_REVIEW_READ, P_LEAVE_SUBMIT, permission_guard
    from app.demo.seed import demo_identities

    identities = {item["id"]: item for item in demo_identities()}
    employee = identities["demo-employee"]
    hr = identities["demo-hr"]
    admin = identities["demo-admin"]
    assert permission_guard.can(
        Principal(
            actor_id=employee["actor"],
            roles=frozenset(employee["roles"]),
            employee_id=employee["employee_id"],
            source="test",
        ),
        P_LEAVE_SUBMIT,
        employee_id=employee["employee_id"],
    )
    assert permission_guard.can(
        Principal(actor_id=hr["actor"], roles=frozenset(hr["roles"]), source="test"),
        P_LEAVE_REVIEW_READ,
    )
    assert not permission_guard.can(
        Principal(actor_id=admin["actor"], roles=frozenset(admin["roles"]), source="test"),
        P_LEAVE_REVIEW_READ,
    )


def test_reset_removes_only_demo_rows(demo_env):
    from app.demo.seed import seed_all_demo_data, reset_demo_data
    from app.models.leave import LeaveEmployee
    from app.repositories.leave_repository import get_leave_repository

    seed_all_demo_data()
    repo = get_leave_repository()
    with repo.session_scope() as session:
        session.add(
            LeaveEmployee(
                employee_id="real_emp_1",
                team_id=None,
                employment_status="active",
                source_system="HRIS",
            )
        )
    removed = reset_demo_data()
    assert removed.get("leave_employees", 0) == 5
    assert repo.get_employee("real_emp_1") is not None
    assert repo.get_employee("demo_emp_001") is None
