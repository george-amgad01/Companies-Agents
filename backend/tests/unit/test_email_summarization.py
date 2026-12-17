"""Summarisation tests for the Email Agent's deterministic engine."""

from __future__ import annotations

import os
import re
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_01 import analyzer
from app.agents.agent_01.schemas import EmailInput

REFERENCE = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[A-Za-z\u0600-\u06FF]{3,}", text.lower()))


def test_summary_is_taken_from_the_email_body():
    email = EmailInput(
        sender="ahmed.samir@niletech.com",
        sender_name="Ahmed Samir (Engineering Manager)",
        subject="Q4 report",
        body=(
            "The Q4 report is due tomorrow at 10 AM. "
            "Please include the delivery risks and the hiring plan. "
            "The board meeting is on Thursday."
        ),
        received_at=REFERENCE,
    )
    analysis = analyzer.analyze_email(email)
    assert analysis.summary
    # Every word of the summary exists in the original email: nothing invented.
    assert _words(analysis.summary) <= _words(email.subject + " " + email.body)
    assert analysis.key_points
    assert analysis.engine == "heuristic"
    assert analysis.llm_status == "not_configured"


def test_quoted_history_is_ignored():
    email = EmailInput(
        sender="mona.adel@niletech.com",
        subject="Re: sprint planning",
        body=(
            "Thanks, I will join the call.\n\n"
            "On Fri, Dec 4, 2026 at 10:12 AM Mona Adel wrote:\n"
            "> The sprint planning session is on Thursday.\n"
        ),
        received_at=REFERENCE,
    )
    analysis = analyzer.analyze_email(email)
    assert "sprint planning session is on Thursday" not in analysis.summary.lower()


def test_empty_body_is_flagged_not_invented():
    email = EmailInput(sender="billing@example.com", subject="Invoice INV-9 attached", body="")
    analysis = analyzer.analyze_email(email)
    assert analysis.content_missing is True
    assert analysis.summary == "Invoice INV-9 attached"
    assert analysis.key_points == []
    assert analysis.priority.confidence < 0.5


def test_arabic_email_is_analysed():
    email = EmailInput(
        sender="m.gaber@university.edu.eg",
        sender_name="د. محمد جابر",
        subject="تسليم المشروع",
        body="برجاء إرسال تقرير المشروع بحلول يوم الخميس. التسليم متأخر عن الموعد.",
        received_at=REFERENCE,
    )
    analysis = analyzer.analyze_email(email)
    assert analysis.language in {"ar", "mixed"}
    assert analysis.summary
    assert _words(analysis.summary) <= _words(email.subject + " " + email.body)
    assert analysis.reply_required is True


def test_main_topic_and_action_are_identified():
    email = EmailInput(
        sender="billing@cairosupplies.com",
        subject="Invoice INV-2291",
        body="Please confirm receipt of this invoice and reference INV-2291 on the transfer.",
        received_at=REFERENCE,
    )
    analysis = analyzer.analyze_email(email)
    assert analysis.main_topic == "Billing or invoice"
    assert analysis.required_action is not None
    assert analysis.action_kind == "deliverable"
