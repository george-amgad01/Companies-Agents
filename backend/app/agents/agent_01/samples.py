"""Realistic sample emails for the Email Agent.

They cover the scenarios the specification asks for: a critical deadline, an
urgent manager request, a normal meeting invitation, a company announcement, a
promotional newsletter, an email with a specific deadline, an email whose
urgency wording is misleading, and one Arabic email. Dates are written
relative to the moment the samples are created so they stay realistic.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional


def build_sample_emails(reference: Optional[datetime] = None) -> list[dict[str, Any]]:
    """Return sample email payloads ready for import."""
    now = reference or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    def received(hours_ago: float) -> str:
        return (now - timedelta(hours=hours_ago)).isoformat()

    return [
        {
            "message_id": "<incident-2026-001@niletech.com>",
            "sender": "layla.hassan@niletech.com",
            "sender_name": "Layla Hassan (Operations Director)",
            "recipient": "amged@niletech.com",
            "subject": "CRITICAL: production database outage, customer portal is down",
            "body": (
                "Our production database cluster failed at 09:12 today and the customer "
                "portal is down for every tenant.\n\n"
                "We need the on-call DBA engaged immediately and a rollback plan by today "
                "5 PM. Please confirm within the hour who is taking the incident and share "
                "the incident channel link.\n\n"
                "This is blocking invoice generation for 300 customers.\n\n"
                "Thanks,\nLayla"
            ),
            "received_at": received(2),
        },
        {
            "message_id": "<q4-report-2026@niletech.com>",
            "sender": "ahmed.samir@niletech.com",
            "sender_name": "Ahmed Samir (Engineering Manager)",
            "recipient": "amged@niletech.com",
            "subject": "Need the Q4 status report by tomorrow morning",
            "body": (
                "Hi Amged,\n\n"
                "I need the Q4 engineering status report by tomorrow 10 AM so I can present "
                "it at the board meeting.\n\n"
                "Please include the delivery risks and the hiring plan. Send it as a PDF and "
                "flag anything that slipped this quarter.\n\n"
                "Best regards,\nAhmed"
            ),
            "received_at": received(5),
        },
        {
            "message_id": "<sprint-planning-2026@niletech.com>",
            "sender": "mona.adel@niletech.com",
            "sender_name": "Mona Adel (Project Coordinator)",
            "recipient": "team@niletech.com",
            "subject": "Invitation: sprint planning, Thursday 11:00 (Zoom)",
            "body": (
                "You are invited to the sprint planning session on Thursday at 11:00 AM.\n\n"
                "The agenda covers the Q1 backlog and the release dates. Please RSVP by "
                "Wednesday so we can book the room.\n\n"
                "The Zoom link is in the calendar invite.\n\n"
                "Mona"
            ),
            "received_at": received(8),
        },
        {
            "message_id": "<holiday-closure-2026@niletech.com>",
            "sender": "people@niletech.com",
            "sender_name": "People Operations",
            "recipient": "all@niletech.com",
            "subject": "Office closed for the winter holiday",
            "body": (
                "Please note that the office will be closed from December 24 to January 2.\n\n"
                "Support coverage will run on a reduced schedule during that period.\n\n"
                "No action is required from you. Badge access resumes on January 3.\n\n"
                "People Operations"
            ),
            "received_at": received(26),
        },
        {
            "message_id": "<techweekly-issue-118@techweekly.io>",
            "sender": "newsletter@techweekly.io",
            "sender_name": "TechWeekly",
            "recipient": "subscribers@techweekly.io",
            "subject": "This week in AI: five tools worth trying",
            "body": (
                "Hello there,\n\n"
                "Here are this week's highlights: five AI tools our editors liked, a 20% off "
                "offer on our premium plan until Friday, and a webinar on prompt design.\n\n"
                "Read the full issue online.\n\n"
                "Unsubscribe at any time."
            ),
            "received_at": received(30),
        },
        {
            "message_id": "<invoice-INV-2291@cairosupplies.com>",
            "sender": "billing@cairosupplies.com",
            "sender_name": "Nour El-Sayed (Cairo Supplies)",
            "recipient": "amged@niletech.com",
            "subject": "Invoice INV-2291 for December, payment due in 12 days",
            "body": (
                "Dear Amged,\n\n"
                "Please find attached invoice INV-2291 for EGP 48,500 covering the December "
                "office supplies order.\n\n"
                "Payment is due within 12 days. Please confirm receipt of this invoice and "
                "reference INV-2291 on the transfer.\n\n"
                "Kind regards,\nNour El-Sayed"
            ),
            "received_at": received(50),
        },
        {
            "message_id": "<brightdeals-urgent-offer@brightdeals.com>",
            "sender": "growth@brightdeals.com",
            "sender_name": "Bright Deals Growth Team",
            "recipient": "amged@niletech.com",
            "subject": "URGENT: your exclusive offer expires soon!!!",
            "body": (
                "URGENT! This is your last chance to grab our biggest deal of the season.\n\n"
                "Upgrade your plan today and save 40%. Offer valid while stocks last.\n\n"
                "Unsubscribe if you no longer wish to receive promotions."
            ),
            "received_at": received(54),
        },
        {
            "message_id": "<project-submission-ar@university.edu.eg>",
            "sender": "m.gaber@university.edu.eg",
            "sender_name": "د. محمد جابر",
            "recipient": "amged@university.edu.eg",
            "subject": "تسليم مشروع مقرر الذكاء الاصطناعي",
            "body": (
                "السلام عليكم أمجد،\n\n"
                "برجاء إرسال تقرير المشروع النهائي وتسليم الكود على المنصة بحلول يوم "
                "الخميس القادم.\n\n"
                "التسليم متأخر عن الموعد المتفق عليه، ولن يُقبل أي تسليم بعد نهاية الأسبوع.\n\n"
                "من فضلك أكد استلامك لهذه الرسالة اليوم.\n\n"
                "د. محمد جابر"
            ),
            "received_at": received(20),
        },
    ]
