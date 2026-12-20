"""Work-calendar unit tests (no LLM, no external services)."""

from datetime import date

from app.agents.agent_02.calendar import WorkCalendarService, parse_weekmask


def test_weekend_only_range_has_no_working_days():
    service = WorkCalendarService()
    assert service.duration(date(2026, 12, 19), date(2026, 12, 20)) == 0.0


def test_inclusive_monday_to_friday_is_five_days():
    service = WorkCalendarService()
    days = service.working_days_between(date(2026, 12, 14), date(2026, 12, 18))
    assert len(days) == 5
    assert days[0] == date(2026, 12, 14)
    assert days[-1] == date(2026, 12, 18)


def test_holiday_reduces_duration():
    service = WorkCalendarService({date(2026, 12, 25)})
    assert service.duration(date(2026, 12, 21), date(2026, 12, 25)) == 4.0


def test_leap_day_is_counted():
    service = WorkCalendarService()
    assert date(2028, 2, 29) in service.working_days_between(
        date(2028, 2, 28), date(2028, 3, 1)
    )


def test_sunday_to_thursday_weekmask():
    mask = parse_weekmask("sun-thu")
    service = WorkCalendarService()
    assert service.duration(date(2026, 12, 20), date(2026, 12, 24), mask) == 5.0
    assert service.duration(date(2026, 12, 25), date(2026, 12, 26), mask) == 0.0


def test_reversed_range_rejected():
    service = WorkCalendarService()
    try:
        service.working_days_between(date(2026, 12, 18), date(2026, 12, 14))
    except ValueError:
        return
    raise AssertionError("Expected ValueError")


def test_first_working_day_skips_weekend():
    service = WorkCalendarService()
    assert service.first_working_day_on_or_after(date(2026, 12, 19)) == date(2026, 12, 21)
