"""Persistence, duplicate prevention and ranking tests."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_01.schemas import EmailInput
from app.agents.agent_01.service import EmailAgentService
from app.repositories.email_repository import EmailRepository

REFERENCE = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)


@pytest.fixture()
def repository(tmp_path):
    repo = EmailRepository(database_url=f"sqlite:///{tmp_path / 'email_agent.db'}")
    repo.init_schema()
    return repo


@pytest.fixture()
def service(repository):
    return EmailAgentService(repository=repository, allow_llm=False)


def _email(message_id: str, subject: str, body: str, sender: str = "colleague@example.com", hours_ago: int = 0):
    from datetime import timedelta

    return {
        "message_id": message_id,
        "sender": sender,
        "subject": subject,
        "body": body,
        "received_at": (REFERENCE - timedelta(hours=hours_ago)).isoformat(),
    }


def test_import_is_idempotent(repository, service):
    payload = _email("<a@example.com>", "Hello", "Please review the draft by tomorrow.")
    first = service.import_emails([payload])
    second = service.import_emails([payload])

    assert first["imported_count"] == 1
    assert second["imported_count"] == 0
    assert second["duplicate_count"] == 1
    assert repository.totals()["total"] == 1


def test_emails_without_message_id_use_a_content_fingerprint(service):
    payload = {"sender": "x@example.com", "subject": "No id", "body": "Same content"}
    first = service.import_emails([payload])
    second = service.import_emails([payload])
    assert first["imported_count"] == 1
    assert second["duplicate_count"] == 1


def test_invalid_email_is_rejected_not_stored(service, repository):
    result = service.import_emails([{"sender": "", "subject": "", "body": ""}])
    assert result["imported_count"] == 0
    assert result["rejected"][0]["error"] == "validation_error"
    assert repository.totals()["total"] == 0


def test_processing_persists_the_analysis(service, repository):
    imported = service.import_emails(
        [
            _email(
                "<invoice@example.com>",
                "Invoice INV-77 due in 12 days",
                "Please confirm receipt of this invoice. Payment is due within 12 days.",
                sender="billing@cairosupplies.com",
            )
        ]
    )
    email_id = imported["imported"][0]
    result = service.process_email(email_id)

    stored = service.get_email(email_id)
    assert result["reprocessed"] is False
    assert stored["processing_status"] == "processed"
    assert stored["summary"]
    assert stored["priority"] == "MEDIUM"
    assert stored["priority_explanation"]
    assert stored["confidence"] is not None
    assert stored["key_points"]
    assert stored["deadlines"]
    assert stored["engine"] == "heuristic"
    assert stored["llm_status"] == "disabled"
    assert stored["rank"] == 1


def test_reprocessing_is_explicit(service):
    imported = service.import_emails([_email("<b@example.com>", "Hello", "Please reply by tomorrow.")])
    email_id = imported["imported"][0]

    first = service.process_email(email_id)
    second = service.process_email(email_id)
    forced = service.process_email(email_id, force=True)

    assert first["reprocessed"] is False
    assert second["reprocessed"] is False  # already processed, untouched
    assert forced["reprocessed"] is True


def test_ranking_orders_by_priority_then_deadline(service):
    payloads = [
        _email("<low@example.com>", "Newsletter", "Unsubscribe at any time. 20% off this week.", hours_ago=1),
        _email(
            "<critical@example.com>",
            "Outage: portal is down",
            "The production outage is blocking payments. Please confirm the rollback plan by today 5 PM.",
            sender="director@example.com",
            hours_ago=3,
        ),
        _email(
            "<medium@example.com>",
            "Invoice due in 20 days",
            "Please confirm receipt of this invoice. Payment is due within 20 days.",
            sender="billing@supplier.com",
            hours_ago=2,
        ),
    ]
    imported = service.import_emails(payloads)
    for email_id in imported["imported"]:
        service.process_email(email_id)

    ranked = service.ranked_emails()
    assert [item["rank"] for item in ranked] == list(range(1, len(ranked) + 1))
    levels = [item["priority"] for item in ranked]
    assert levels[0] == "CRITICAL"
    assert levels[-1] == "LOW"
    order = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
    assert all(order[a] >= order[b] for a, b in zip(levels, levels[1:]))


def test_stats_count_by_priority(service):
    imported = service.import_emails(
        [
            _email("<s1@example.com>", "Portal outage", "Production outage blocks payments today."),
            _email("<s2@example.com>", "Weekly digest", "Unsubscribe any time. Promotion inside."),
        ]
    )
    for email_id in imported["imported"]:
        service.process_email(email_id)

    stats = service.stats()
    assert stats["total_emails"] == 2
    assert stats["processed"] == 2
    assert stats["critical"] + stats["high"] + stats["medium"] + stats["low"] == 2
