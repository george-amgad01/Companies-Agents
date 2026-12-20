"""Natural-language leave type resolution is conservative and fail-closed."""

from app.repositories.leave_repository import LeaveRepository
from tests.leave_fixtures import seeded_repository


def test_exact_and_suffixed_types_resolve(tmp_path):
    repo = seeded_repository(tmp_path / "resolve.db")
    assert repo.resolve_leave_type("annual") == "annual"
    assert repo.resolve_leave_type("Annual Leave") == "annual"
    assert repo.resolve_leave_type("ANNUAL LEAVE") == "annual"


def test_unknown_type_is_not_fabricated(tmp_path):
    repo = seeded_repository(tmp_path / "resolve.db")
    assert repo.resolve_leave_type("sabbatical-of-unknown-type") == "sabbatical-of-unknown-type"
