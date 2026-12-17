"""Deadline parsing helpers shared by the Meeting Agent and orchestrator.

Relative deadlines ("today", "tomorrow", weekday names) can only be resolved
when the meeting date is known. Unresolvable values return ``None`` — the
agent never fabricates a date.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional


def normalize_deadline(
    deadline: object, meeting_date: Optional[datetime] = None
) -> Optional[datetime]:
    """Parse an ISO date or a relative deadline into a UTC-aware datetime.

    An ISO date without an explicit time is interpreted as end of that day.
    """
    if not isinstance(deadline, str) or not deadline.strip():
        return None

    value = deadline.strip().lower()

    # ISO dates (including a bare YYYY-MM-DD).
    try:
        parsed = datetime.fromisoformat(value.upper().replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        if len(value) == 10:
            parsed = parsed.replace(hour=23, minute=59, second=59)
        return parsed
    except ValueError:
        pass

    # Relative deadlines require the actual meeting date.
    if meeting_date is None:
        return None
    if meeting_date.tzinfo is None:
        meeting_date = meeting_date.replace(tzinfo=timezone.utc)

    base = meeting_date.replace(
        hour=23, minute=59, second=59, microsecond=0
    )

    if value == "today":
        return base
    if value == "tomorrow":
        return base + timedelta(days=1)

    weekdays = {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6,
    }
    if value in weekdays:
        days = (weekdays[value] - base.weekday()) % 7
        return base + timedelta(days=days)

    return None
