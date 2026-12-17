"""Deadline normalization tests."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.utils.deadline_utils import normalize_deadline


def test_rejects_empty_or_non_string_values():
    assert normalize_deadline(None) is None
    assert normalize_deadline("") is None
    assert normalize_deadline(123) is None


def test_iso_datetime_is_utc_aware():
    result = normalize_deadline("2026-12-20T10:00:00Z")
    assert result is not None
    assert result.tzinfo is not None
    assert result.hour == 10


def test_bare_date_means_end_of_day():
    result = normalize_deadline("2026-12-20")
    assert result is not None
    assert (result.hour, result.minute, result.second) == (23, 59, 59)


def test_relative_deadlines_require_meeting_date():
    assert normalize_deadline("tomorrow") is None
    meeting_date = datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)
    assert normalize_deadline("today", meeting_date).day == 17
    assert normalize_deadline("tomorrow", meeting_date).day == 18


def test_weekday_deadline_uses_next_occurrence():
    # 2026-12-17 is a Thursday.
    meeting_date = datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)
    result = normalize_deadline("Friday", meeting_date)
    assert result is not None
    assert result.weekday() == 4
    assert result.day == 18


def test_unrecognized_deadline_returns_none():
    meeting_date = datetime(2026, 12, 17, 9, 0, tzinfo=timezone.utc)
    assert normalize_deadline("sometime next month", meeting_date) is None
