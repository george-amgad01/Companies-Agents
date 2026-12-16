from datetime import datetime, timedelta, timezone


def normalize_deadline(deadline, meeting_date=None):

    if not isinstance(deadline, str) or not deadline.strip():
        return None

    deadline = deadline.strip().lower()

    # Handle ISO dates
    try:
        parsed = datetime.fromisoformat(
            deadline.upper().replace("Z", "+00:00")
        )

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)

        if len(deadline) == 10:
            parsed = parsed.replace(
                hour=23,
                minute=59,
                second=59
            )

        return parsed

    except ValueError:
        pass

    # Relative dates require the actual meeting date
    if meeting_date is None:
        return None

    if meeting_date.tzinfo is None:
        meeting_date = meeting_date.replace(
            tzinfo=timezone.utc
        )

    base = meeting_date.replace(
        hour=23,
        minute=59,
        second=59,
        microsecond=0
    )

    if deadline == "today":
        return base

    if deadline == "tomorrow":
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

    if deadline in weekdays:
        days = (
            weekdays[deadline] - base.weekday()
        ) % 7

        return base + timedelta(days=days)

    return None