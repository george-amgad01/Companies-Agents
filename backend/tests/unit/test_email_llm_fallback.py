"""Kilo Gateway failure handling: never fabricate, always label the engine."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_01.service import EmailAgentService
from app.agents.agent_01.schemas import EmailInput
from app.repositories.email_repository import EmailRepository

REFERENCE = datetime(2026, 12, 6, 9, 0, tzinfo=timezone.utc)


class FakeGateway:
    """Stands in for KiloGatewayClient with scripted replies."""

    def __init__(self, replies, configured: bool = True):
        self._replies = list(replies)
        self._configured = configured
        self.model = "fake-model"
        self.calls = 0

    def is_configured(self) -> bool:
        return self._configured

    def chat(self, messages, **kwargs):  # noqa: ARG002 - signature mirrors the client
        self.calls += 1
        index = min(self.calls - 1, len(self._replies) - 1)
        return self._replies[index]


@pytest.fixture()
def repository(tmp_path):
    repo = EmailRepository(database_url=f"sqlite:///{tmp_path / 'llm.db'}")
    repo.init_schema()
    return repo


def _email() -> EmailInput:
    return EmailInput(
        sender="ahmed.samir@niletech.com",
        sender_name="Ahmed Samir (Engineering Manager)",
        subject="Q4 report",
        body="Please send the Q4 report by tomorrow 10 AM so I can present it.",
        received_at=REFERENCE,
    )


def test_not_configured_gateway_falls_back_and_labels_the_engine(repository):
    gateway = FakeGateway([], configured=False)
    service = EmailAgentService(repository=repository, llm_client=gateway)
    analysis = service.analyze(_email())

    assert analysis.engine == "heuristic"
    assert analysis.llm_status == "not_configured"
    assert analysis.summary
    assert gateway.calls == 0


def test_gateway_error_falls_back_without_fabricating(repository):
    gateway = FakeGateway([{"status": "error", "message": "timeout", "content": None}])
    service = EmailAgentService(repository=repository, llm_client=gateway)
    analysis = service.analyze(_email())

    assert analysis.engine == "heuristic"
    assert analysis.llm_status == "error"
    assert analysis.summary


def test_invalid_json_falls_back_after_one_repair_attempt(repository):
    gateway = FakeGateway(
        [{"status": "success", "content": "not json at all"},
         {"status": "success", "content": "still not json"}]
    )
    service = EmailAgentService(repository=repository, llm_client=gateway)
    analysis = service.analyze(_email())

    assert gateway.calls == 2
    assert analysis.engine == "heuristic"
    assert analysis.llm_status == "invalid_response"


def test_invalid_priority_value_is_rejected(repository):
    bad = {
        "summary": "Report due tomorrow.",
        "priority_level": "SUPER-URGENT",
    }
    gateway = FakeGateway(
        [{"status": "success", "content": json.dumps(bad)},
         {"status": "success", "content": json.dumps(bad)}]
    )
    service = EmailAgentService(repository=repository, llm_client=gateway)
    analysis = service.analyze(_email())
    assert analysis.engine == "heuristic"
    assert analysis.llm_status == "invalid_response"


def test_valid_gateway_response_is_used_and_labelled(repository):
    payload = {
        "summary": "Ahmed needs the Q4 report before tomorrow's board meeting.",
        "main_topic": "Report deadline",
        "key_points": ["Report due tomorrow 10 AM", "Needed for the board meeting"],
        "deadlines": [{"text": "tomorrow 10 AM", "date": "2026-12-07"}],
        "required_action": "Send the Q4 report",
        "reply_required": True,
        "priority_level": "HIGH",
        "priority_reason": "A manager needs a deliverable before tomorrow's board meeting.",
        "confidence": 0.88,
        "language": "en",
    }
    gateway = FakeGateway([{"status": "success", "content": json.dumps(payload), "latency_ms": 12.0}])
    service = EmailAgentService(repository=repository, llm_client=gateway)
    analysis = service.analyze(_email())

    assert analysis.engine == "kilo_gateway"
    assert analysis.llm_status == "success"
    assert analysis.summary == payload["summary"]
    assert analysis.priority.level == "HIGH"
    assert analysis.priority.confidence == 0.88
    assert "board meeting" in analysis.priority.explanation


def test_fenced_json_is_accepted(repository):
    payload = {
        "summary": "Report due tomorrow.",
        "priority_level": "HIGH",
        "priority_reason": "Deadline tomorrow.",
    }
    gateway = FakeGateway(
        [{"status": "success", "content": "```json\n" + json.dumps(payload) + "\n```"}]
    )
    service = EmailAgentService(repository=repository, llm_client=gateway)
    analysis = service.analyze(_email())
    assert analysis.engine == "kilo_gateway"
    assert analysis.summary == "Report due tomorrow."
