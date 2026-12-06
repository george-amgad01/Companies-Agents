"""Deadline extraction tests for the Email Agent."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_01.deadlines import extract_deadlines

REFERENCE = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)  # a Sunday


def test_explicit_iso_date():
    found = extract_deadlines("Report", "Submit the file by 2026-12-12 please.", REFERENCE)
    assert found[0].resolved_at.date().isoformat() == "2026-12-12"
    assert found[0].days_remaining == 6.33


def test_month_name_with_time():
    found = extract_deadlines("Deadline", "The draft is due December 12 at 5 PM.", REFERENCE)
    assert found[0].resolved_at.date().isoformat() == "2026-12-12"
    assert found[0].resolved_at.hour == 17


def test_day_first_numeric_date():
    found = extract_deadlines("Invoice", "Payment is due 24/12/2026.", REFERENCE)
    assert found[0].resolved_at.date().isoformat() == "2026-12-24"


def test_relative_tomorrow():
    found = extract_deadlines("Status", "Please send it by tomorrow morning.", REFERENCE)
    assert found[0].resolved_at.date().isoformat() == "2026-12-07"
    assert 0 < found[0].days_remaining <= 1.5


def test_time_window_within_hours():
    found = extract_deadlines("Incident", "We need a rollback within 48 hours.", REFERENCE)
    assert found[0].kind == "time_window"
    assert 1.9 <= found[0].days_remaining <= 2.1


def test_weekday_reference():
    found = extract_deadlines("Meeting", "Please RSVP by Wednesday.", REFERENCE)
    assert found[0].resolved_at.date().isoformat() == "2026-12-09"


def test_arabic_tomorrow():
    found = extract_deadlines("تسليم", "برجاء إرسال التقرير غدا.", REFERENCE)
    assert found[0].resolved_at.date().isoformat() == "2026-12-07"


def test_no_deadline_returns_empty_list():
    assert extract_deadlines("Hello", "Thanks for the update, no dates here.", REFERENCE) == []
