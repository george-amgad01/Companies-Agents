"""Policy engine unit tests."""

from datetime import date

from app.agents.agent_02.calendar import WorkCalendarService
from app.agents.agent_02.policy import PolicyEngine
from tests.leave_fixtures import seeded_repository


def test_missing_policy_requires_configuration(tmp_path):
    repo = seeded_repository(tmp_path / "policy.db")
    result = PolicyEngine(repo).validate(
        repo.get_employee("emp-1"), "sick", date(2030, 1, 7), date(2030, 1, 8)
    )
    assert result.ok is False
    assert result.code == "configuration_required"


def test_approved_policy_passes(tmp_path):
    repo = seeded_repository(tmp_path / "policy.db")
    result = PolicyEngine(repo).validate(
        repo.get_employee("emp-1"), "annual", date(2030, 1, 7), date(2030, 1, 8)
    )
    assert result.ok is True
    assert result.policy_version_id == "pol_test_annual"
    assert result.working_days == 2.0


def test_weekend_only_range_rejected(tmp_path):
    repo = seeded_repository(tmp_path / "policy.db")
    result = PolicyEngine(repo).validate(
        repo.get_employee("emp-1"), "annual", date(2030, 1, 5), date(2030, 1, 6)
    )
    assert result.code == "invalid_duration"


def test_max_days_enforced(tmp_path):
    repo = seeded_repository(tmp_path / "policy.db")
    result = PolicyEngine(repo).validate(
        repo.get_employee("emp-1"), "annual", date(2030, 1, 7), date(2030, 2, 20)
    )
    assert result.code == "max_days_exceeded"


def test_holiday_reduces_duration(tmp_path):
    repo = seeded_repository(tmp_path / "policy.db")
    holiday = date(2030, 1, 7)
    from tests.leave_fixtures import add_holiday

    add_holiday(repo, holiday)
    calendar = WorkCalendarService(repo.get_holidays(holiday, date(2030, 1, 8)))
    result = PolicyEngine(repo).validate(
        repo.get_employee("emp-1"), "annual", holiday, date(2030, 1, 8), calendar=calendar
    )
    assert result.working_days == 1.0


def test_effective_date_versioning(tmp_path):
    repo = seeded_repository(tmp_path / "policy.db")
    repo.create_policy_version(
        {
            "id": "pol_test_annual_v2",
            "type_code": "annual",
            "version": "v2",
            "effective_from": date(2031, 1, 1),
            "rules": {"auto_approve_enabled": False},
            "source": "TEST_FIXTURE",
            "approved": True,
        }
    )
    old = PolicyEngine(repo).validate(
        repo.get_employee("emp-1"), "annual", date(2030, 1, 7), date(2030, 1, 8)
    )
    new = PolicyEngine(repo).validate(
        repo.get_employee("emp-1"), "annual", date(2031, 1, 7), date(2031, 1, 8)
    )
    assert old.policy_version_id == "pol_test_annual"
    assert new.policy_version_id == "pol_test_annual_v2"
