"""Priority classification and ranking tests."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_01 import analyzer, priority
from app.agents.agent_01.samples import build_sample_emails
from app.agents.agent_01.schemas import EmailInput

REFERENCE = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)


def _analysis(subject: str, body: str, sender: str = "colleague@example.com", sender_name: str | None = None):
    email = EmailInput(
        sender=sender, sender_name=sender_name, subject=subject, body=body, received_at=REFERENCE
    )
    return analyzer.analyze_email(email)


def test_sample_emails_cover_every_priority_level():
    levels = {}
    for payload in build_sample_emails(REFERENCE):
        email = EmailInput(**payload)
        analysis = analyzer.analyze_email(email, email.received_at)
        levels[email.subject] = analysis.priority.level

    by_subject = levels
    assert by_subject["CRITICAL: production database outage, customer portal is down"] == "CRITICAL"
    assert by_subject["Need the Q4 status report by tomorrow morning"] == "HIGH"
    assert by_subject["Invitation: sprint planning, Thursday 11:00 (Zoom)"] == "MEDIUM"
    assert by_subject["Office closed for the winter holiday"] == "LOW"
    assert by_subject["This week in AI: five tools worth trying"] == "LOW"
    assert by_subject["Invoice INV-2291 for December, payment due in 12 days"] == "MEDIUM"
    assert by_subject["URGENT: your exclusive offer expires soon!!!"] == "LOW"
    arabic = by_subject["تسليم مشروع مقرر الذكاء الاصطناعي"]
    assert arabic in {"HIGH", "CRITICAL"}


def test_urgency_keyword_alone_is_not_enough():
    analysis = _analysis(
        "URGENT: please read",
        "This is very urgent and important. Just a quick note about the team photo.",
    )
    assert analysis.priority.level == "LOW"
    assert "sufficient evidence" in analysis.priority.explanation
    assert analysis.priority.confidence <= 0.6


def test_deadline_and_impact_raise_priority():
    analysis = _analysis(
        "Contract signature needed",
        "The legal contract must be signed by today 4 PM or the payment is blocked. Please sign it today.",
        sender="layla.hassan@niletech.com",
        sender_name="Layla Hassan (Operations Director)",
    )
    assert analysis.priority.level == "CRITICAL"
    assert analysis.priority.score >= priority.CRITICAL_THRESHOLD


def test_newsletter_is_low_even_with_a_deadline():
    analysis = _analysis(
        "Offer ends Friday",
        "Big discount on our premium plan until Friday. Unsubscribe at any time.",
        sender="newsletter@example.com",
    )
    assert analysis.priority.level == "LOW"
    assert any(s.signal == "promotional_cap" for s in analysis.priority.signals)


def test_meeting_without_pressure_stays_medium():
    analysis = _analysis(
        "Invitation: weekly sync",
        "You are invited to the weekly sync on Thursday at 11:00. Please RSVP by Wednesday.",
        sender="mona.adel@niletech.com",
        sender_name="Mona Adel (Project Coordinator)",
    )
    assert analysis.priority.level == "MEDIUM"


def test_every_email_gets_an_explanation_and_confidence():
    analysis = _analysis("Quick question", "Can you confirm the room number?")
    assert analysis.priority.explanation
    assert 0.2 <= analysis.priority.confidence <= 0.95
    assert analysis.priority.level in {"CRITICAL", "HIGH", "MEDIUM", "LOW"}


def test_level_thresholds():
    assert priority.level_for_score(80) == "CRITICAL"
    assert priority.level_for_score(60) == "HIGH"
    assert priority.level_for_score(30) == "MEDIUM"
    assert priority.level_for_score(10) == "LOW"
    assert priority.priority_rank_value("CRITICAL") > priority.priority_rank_value("LOW")
