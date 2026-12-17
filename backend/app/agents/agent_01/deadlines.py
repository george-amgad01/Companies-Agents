"""Deadline extraction for the Email Agent.

Recognises explicit dates (ISO, ``12/12/2026``, ``December 12``, ``12 December``),
relative expressions (``tomorrow``, ``within 48 hours``, ``end of week``),
weekday references (``by Friday``) and their Arabic equivalents (``غدا``,
``خلال 48 ساعة``, ``نهاية الأسبوع``). Dates are resolved against the moment the
email was received, so a stored email keeps the deadline it actually had.

Numeric ``d/m/y`` dates are read day-first, which is the convention used in
Egypt; this assumption is documented rather than hidden.
"""

from __future__ import annotations

import calendar
import re
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

from app.agents.agent_01.schemas import DeadlineInfo

MONTHS: dict[str, int] = {}
for _index, _name in enumerate(calendar.month_name):
    if _name:
        MONTHS[_name.lower()] = _index
for _index, _name in enumerate(calendar.month_abbr):
    if _name:
        MONTHS[_name.lower()] = _index
MONTHS["sept"] = 9

WEEKDAYS: dict[str, int] = {}
for _index, _name in enumerate(calendar.day_name):
    WEEKDAYS[_name.lower()] = _index
for _index, _name in enumerate(calendar.day_abbr):
    WEEKDAYS[_name.lower()] = _index
WEEKDAYS.update({"tues": 1, "weds": 2, "thurs": 3})

ARABIC_WEEKDAYS = {
    "الاثنين": 0,
    "الإثنين": 0,
    "الثلاثاء": 1,
    "الأربعاء": 2,
    "الاربعاء": 2,
    "الخميس": 3,
    "الجمعة": 4,
    "السبت": 5,
    "الأحد": 6,
}

_MONTH_ALT = "|".join(sorted((re.escape(m) for m in MONTHS), key=len, reverse=True))
_WEEKDAY_ALT = "|".join(sorted((re.escape(d) for d in WEEKDAYS), key=len, reverse=True))
_AR_WEEKDAY_ALT = "|".join(sorted((re.escape(d) for d in ARABIC_WEEKDAYS), key=len, reverse=True))

ISO_RE = re.compile(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b")
DMY_RE = re.compile(r"\b(\d{1,2})[/.](\d{1,2})[/.](20\d{2})\b")
MONTH_FIRST_RE = re.compile(
    rf"\b({_MONTH_ALT})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s*(20\d{{2}}))?\b", re.IGNORECASE
)
DAY_FIRST_RE = re.compile(
    rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_ALT})\.?(?:,?\s*(20\d{{2}}))?\b",
    re.IGNORECASE,
)
WEEKDAY_RE = re.compile(
    rf"\b(?:by|before|on|due|until)\s+({_WEEKDAY_ALT})\b", re.IGNORECASE
)
AR_WEEKDAY_RE = re.compile(rf"(?:بحلول|قبل|يوم)\s*({_AR_WEEKDAY_ALT})")
TIME_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", re.IGNORECASE)

RELATIVE_RULES: list[tuple[re.Pattern[str], str, tuple[str, int]]] = [
    (re.compile(r"\b(end of day|eod|by the end of today)\b", re.IGNORECASE), "time_window", ("hours", 8)),
    (re.compile(r"\b(today|tonight)\b", re.IGNORECASE), "relative_date", ("days", 0)),
    (re.compile(r"\b(tomorrow|by tomorrow)\b", re.IGNORECASE), "relative_date", ("days", 1)),
    (re.compile(r"\bend of (?:the )?week\b", re.IGNORECASE), "relative_date", ("eow", 0)),
    (re.compile(r"\bnext week\b", re.IGNORECASE), "relative_date", ("days", 7)),
    (re.compile(r"\bin (\d{1,2}) (hour|hours|day|days|week|weeks)\b", re.IGNORECASE), "relative_date", ("dynamic", 0)),
    (re.compile(r"\bwithin (\d{1,2}) (hour|hours|day|days|week|weeks)\b", re.IGNORECASE), "time_window", ("dynamic", 0)),
    (re.compile(r"(اليوم|نهاية اليوم)"), "relative_date", ("days", 0)),
    (re.compile(r"(غدا|غداً|بكرة)"), "relative_date", ("days", 1)),
    (re.compile(r"بعد غد"), "relative_date", ("days", 2)),
    (re.compile(r"(نهاية الأسبوع|نهاية الاسبوع)"), "relative_date", ("eow", 0)),
    (re.compile(r"(الأسبوع القادم|الاسبوع القادم)"), "relative_date", ("days", 7)),
    (re.compile(r"خلال (\d{1,2}) (ساعة|ساعات|يوم|أيام|ايام|أسبوع|اسبوع|أسابيع)"), "time_window", ("dynamic_ar", 0)),
]

_UNIT_DAYS = {
    "hour": 1 / 24,
    "hours": 1 / 24,
    "day": 1,
    "days": 1,
    "week": 7,
    "weeks": 7,
}
_AR_UNIT_DAYS = {
    "ساعة": 1 / 24,
    "ساعات": 1 / 24,
    "يوم": 1,
    "أيام": 1,
    "ايام": 1,
    "أسبوع": 7,
    "اسبوع": 7,
    "أسابيع": 7,
}


def _default_time(reference: datetime) -> datetime:
    """Use 17:00 on the target day when the email gives no clock time."""
    return reference.replace(hour=17, minute=0, second=0, microsecond=0)


def _time_from_context(text: str, start: int, end: int, fallback: datetime) -> datetime:
    """Look for ``5 PM`` / ``17:00`` next to the date and apply it."""
    window = text[max(0, start - 40) : min(len(text), end + 40)]
    match = TIME_RE.search(window)
    if match:
        hour = int(match.group(1))
        minute = int(match.group(2) or 0)
        meridiem = match.group(3).lower()
        if meridiem == "pm" and hour < 12:
            hour += 12
        if meridiem == "am" and hour == 12:
            hour = 0
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return fallback.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return fallback


def _safe_date(year: int, month: int, day: int) -> Optional[datetime]:
    try:
        return datetime(year, month, day)
    except ValueError:
        return None


def _month_reference_year(month: int, day: int, reference: datetime) -> int:
    """Assume the next occurrence when no year is written."""
    candidate = _safe_date(reference.year, month, day)
    if candidate is not None and candidate.date() < reference.date():
        return reference.year + 1
    return reference.year


def _weekday_target(weekday: int, reference: datetime) -> datetime:
    delta = (weekday - reference.weekday()) % 7
    if delta == 0:
        target = reference.replace(hour=17, minute=0, second=0, microsecond=0)
        if reference >= target:
            delta = 7
    return reference + timedelta(days=delta)


def _collect(text: str, reference: datetime) -> list[tuple[datetime, str, str]]:
    found: list[tuple[datetime, str, str]] = []

    for match in ISO_RE.finditer(text):
        resolved = _safe_date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if resolved:
            found.append((_time_from_context(text, *match.span(), _default_time(resolved)), "explicit_date", match.group(0)))

    for match in DMY_RE.finditer(text):
        resolved = _safe_date(int(match.group(3)), int(match.group(2)), int(match.group(1)))
        if resolved:
            found.append((_time_from_context(text, *match.span(), _default_time(resolved)), "explicit_date", match.group(0)))

    for match in MONTH_FIRST_RE.finditer(text):
        month = MONTHS[match.group(1).lower()]
        day = int(match.group(2))
        year = int(match.group(3)) if match.group(3) else _month_reference_year(month, day, reference)
        resolved = _safe_date(year, month, day)
        if resolved:
            found.append((_time_from_context(text, *match.span(), _default_time(resolved)), "explicit_date", match.group(0)))

    for match in DAY_FIRST_RE.finditer(text):
        month = MONTHS[match.group(2).lower()]
        day = int(match.group(1))
        year = int(match.group(3)) if match.group(3) else _month_reference_year(month, day, reference)
        resolved = _safe_date(year, month, day)
        if resolved:
            found.append((_time_from_context(text, *match.span(), _default_time(resolved)), "explicit_date", match.group(0)))

    for match in WEEKDAY_RE.finditer(text):
        target = _weekday_target(WEEKDAYS[match.group(1).lower()], reference)
        found.append((_time_from_context(text, *match.span(), target), "weekday", match.group(0)))

    for match in AR_WEEKDAY_RE.finditer(text):
        target = _weekday_target(ARABIC_WEEKDAYS[match.group(1)], reference)
        found.append((_time_from_context(text, *match.span(), target), "weekday", match.group(0)))

    for pattern, kind, rule in RELATIVE_RULES:
        for match in pattern.finditer(text):
            mode, amount = rule
            if mode == "days":
                resolved = reference + timedelta(days=amount)
            elif mode == "hours":
                resolved = reference + timedelta(hours=amount)
            elif mode == "eow":
                resolved = _weekday_target(4, reference)
            elif mode == "dynamic":
                unit = match.group(2).lower()
                resolved = reference + timedelta(days=float(match.group(1)) * _UNIT_DAYS[unit])
            else:  # dynamic_ar
                unit = match.group(2)
                resolved = reference + timedelta(days=float(match.group(1)) * _AR_UNIT_DAYS[unit])
            resolved = _time_from_context(text, *match.span(), resolved)
            found.append((resolved, kind, match.group(0)))
    return found


def extract_deadlines(
    subject: str,
    body: str,
    reference: Optional[datetime] = None,
    limit: int = 5,
) -> list[DeadlineInfo]:
    """Return the deadlines found in an email, soonest first."""
    reference = reference or datetime.now(timezone.utc)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)

    text = f"{subject or ''}\n{body or ''}"
    candidates = _collect(text, reference)

    # Explicit dates win over relative wording for the same calendar day.
    candidates.sort(key=lambda item: (item[1] != "explicit_date", item[0]))
    seen_days: set[tuple[int, int, int]] = set()
    deadlines: list[DeadlineInfo] = []
    for resolved, kind, phrase in candidates:
        key = (resolved.year, resolved.month, resolved.day)
        if key in seen_days:
            continue
        seen_days.add(key)
        aware = resolved.replace(tzinfo=timezone.utc)
        days = (aware - reference).total_seconds() / 86400
        deadlines.append(
            DeadlineInfo(
                text=phrase.strip(),
                kind=kind,
                resolved_at=aware,
                days_remaining=round(days, 2),
            )
        )

    deadlines.sort(key=lambda d: d.resolved_at or reference)
    return deadlines[:limit]


def soonest(deadlines: Iterable[DeadlineInfo]) -> Optional[DeadlineInfo]:
    """Return the deadline with the smallest remaining time."""
    dated = [d for d in deadlines if d.days_remaining is not None]
    return min(dated, key=lambda d: d.days_remaining or 0.0) if dated else None
