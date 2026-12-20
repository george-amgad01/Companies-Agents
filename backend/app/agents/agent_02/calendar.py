"""Authoritative work-calendar and leave-duration calculation.

Date-only values are used for leave days so daylight-saving transitions never
affect duration. Event timestamps remain UTC. The engine is deterministic and
independent of the ledger.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Iterable, Optional

WEEKDAY_NAMES = {
    "mon": 0, "monday": 0,
    "tue": 1, "tuesday": 1,
    "wed": 2, "wednesday": 2,
    "thu": 3, "thursday": 3,
    "fri": 4, "friday": 4,
    "sat": 5, "saturday": 5,
    "sun": 6, "sunday": 6,
}
DEFAULT_WEEKMASK = frozenset({0, 1, 2, 3, 4})


def parse_weekmask(value: Optional[Any]) -> frozenset[int]:
    if not value:
        return DEFAULT_WEEKMASK
    if isinstance(value, (list, tuple, set, frozenset)):
        days: set[int] = set()
        for token in value:
            if isinstance(token, int) and 0 <= token <= 6:
                days.add(token)
                continue
            resolved = WEEKDAY_NAMES.get(str(token).strip().lower())
            if resolved is not None:
                days.add(resolved)
        return frozenset(days) or DEFAULT_WEEKMASK
    text = str(value).strip().lower()
    if "-" in text:
        parts = [p.strip() for p in text.split("-")]
        if len(parts) == 2 and parts[0] in WEEKDAY_NAMES and parts[1] in WEEKDAY_NAMES:
            start, end = WEEKDAY_NAMES[parts[0]], WEEKDAY_NAMES[parts[1]]
            if start <= end:
                return frozenset(range(start, end + 1))
            # Wrap-around range, e.g. sun-thu.
            return frozenset({*range(start, 7), *range(0, end + 1)})
    tokens = [t.strip() for t in text.replace(",", " ").split()]
    resolved_days = {WEEKDAY_NAMES[t] for t in tokens if t in WEEKDAY_NAMES}
    return frozenset(resolved_days) or DEFAULT_WEEKMASK


class WorkCalendarService:
    def __init__(self, holidays: Optional[Iterable[date]] = None) -> None:
        self.holidays: set[date] = set(holidays or [])

    def is_working_day(self, day: date, weekmask: frozenset[int]) -> bool:
        return day.weekday() in weekmask and day not in self.holidays

    def working_days_between(
        self, start: date, end: date, weekmask: Optional[Any] = None
    ) -> list[date]:
        if end < start:
            raise ValueError("end date precedes start date")
        mask = parse_weekmask(weekmask)
        days: list[date] = []
        current = start
        while current <= end:
            if self.is_working_day(current, mask):
                days.append(current)
            current += timedelta(days=1)
        return days

    def duration(
        self, start: date, end: date, weekmask: Optional[Any] = None
    ) -> float:
        return float(len(self.working_days_between(start, end, weekmask)))

    def first_working_day_on_or_after(
        self, day: date, weekmask: Optional[Any] = None, limit: int = 30
    ) -> Optional[date]:
        mask = parse_weekmask(weekmask)
        current = day
        for _ in range(limit):
            if self.is_working_day(current, mask):
                return current
            current += timedelta(days=1)
        return None
