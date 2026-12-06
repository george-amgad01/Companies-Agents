"""BaseAgent contract tests for the Email Agent."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_01.agent import Agent01, EmailAgent
from app.agents.agent_01.service import EmailAgentService
from app.agents.base.base_agent import BaseAgent
from app.repositories.email_repository import EmailRepository


@pytest.fixture()
def agent(tmp_path):
    repo = EmailRepository(database_url=f"sqlite:///{tmp_path / 'agent.db'}")
    repo.init_schema()
    return EmailAgent(service=EmailAgentService(repository=repo, allow_llm=False))


def test_agent_metadata_matches_the_catalog():
    meta = EmailAgent().metadata()
    assert meta["agent_id"] == "agent_01"
    assert meta["implementation_status"] == "ready"
    assert "email.summarize" in meta["capabilities"]
    assert meta["permission_requirements"] == ["email:read", "email:analyze", "email:store"]
    assert Agent01 is EmailAgent


def test_agent_is_registered_with_base_agent():
    assert BaseAgent.get_registered("agent_01") is EmailAgent


def test_default_action_reports_status(agent):
    result = agent.execute({})
    assert result["result"] == "success"
    assert result["action"] == "status"
    assert result["data"]["agent_id"] == "agent_01"
    assert result["data"]["llm"]["provider"] == "kilo_gateway"


def test_process_one_email(agent):
    result = agent.execute(
        {
            "action": "process_email",
            "email": {
                "sender": "ahmed.samir@niletech.com",
                "sender_name": "Ahmed Samir (Engineering Manager)",
                "subject": "Q4 report",
                "body": "Please send the Q4 report by tomorrow 10 AM.",
            },
        }
    )
    assert result["result"] == "success"
    email = result["data"]["email"]
    assert email["priority"] in {"HIGH", "CRITICAL"}
    assert email["summary"]
    assert email["processing_status"] == "processed"


def test_import_then_rank_and_stats(agent):
    imported = agent.execute(
        {
            "action": "import_emails",
            "emails": [
                {
                    "message_id": "<one@example.com>",
                    "sender": "director@example.com",
                    "subject": "Portal outage",
                    "body": "Production outage blocks payments. Please confirm the rollback plan by today 5 PM.",
                },
                {
                    "message_id": "<two@example.com>",
                    "sender": "newsletter@example.com",
                    "subject": "Weekly digest",
                    "body": "Unsubscribe any time.",
                },
            ],
        }
    )
    assert imported["data"]["imported_count"] == 2

    processed = agent.execute({"action": "process_pending"})
    assert processed["data"]["processed_count"] == 2

    ranked = agent.execute({"action": "list_ranked"})
    assert ranked["data"]["emails"][0]["priority"] == "CRITICAL"
    assert ranked["data"]["emails"][0]["rank"] == 1

    stats = agent.execute({"action": "stats"})
    assert stats["data"]["total_emails"] == 2


def test_invalid_input_is_reported_not_raised(agent):
    result = agent.execute({"action": "process_email", "email": {"sender": "", "subject": "", "body": ""}})
    assert result["result"] == "error"
    assert result["error_code"] == "validation_error"


def test_unknown_action_is_rejected(agent):
    result = agent.execute({"action": "delete_everything"})
    assert result["result"] == "error"
    assert "Unknown action" in result["message"]


def test_missing_email_id_is_reported(agent):
    result = agent.execute({"action": "get_email"})
    assert result["result"] == "error"
    assert "email_id" in result["message"]


def test_analyze_action_does_not_persist(agent):
    result = agent.execute(
        {
            "action": "analyze_email",
            "email": {"sender": "a@b.com", "subject": "Hello", "body": "Please reply by Friday."},
        }
    )
    assert result["result"] == "success"
    assert result["data"]["priority"]["level"] in {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
    assert agent.execute({"action": "stats"})["data"]["total_emails"] == 0
