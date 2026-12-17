"""Unit tests for the Meeting Agent (agent_06) and employee task tracking."""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_06.agent import Agent06
from app.core.exceptions import ValidationError
from app.orchestration import orchestrator as orchestrator_module
from app.orchestration.orchestrator import CentralOrchestrator
from app.orchestration.graph_builder import build_graph


SAMPLE_ANALYSIS = {
    "summary": "The team discussed the project launch.",
    "decisions": [
        {
            "description": "Launch the project next week.",
            "evidence": "We agreed to launch the project next week.",
        }
    ],
    "action_items": [
        {
            "title": "Prepare the launch report.",
            "employee_name": "Ahmed",
            "deadline": "Friday",
            "confidence": "high",
            "evidence": "Ahmed will prepare the launch report by Friday.",
        }
    ],
}


class FakeKiloClient:
    def __init__(self, content: str, status: str = "success") -> None:
        self.content = content
        self.status = status

    def is_configured(self) -> bool:
        return True

    def chat(self, **kwargs):
        return {
            "status": self.status,
            "content": self.content,
            "model": "test-model",
        }


@pytest.fixture
def orchestrator_instance(monkeypatch):
    """Isolated orchestrator with persistence stubbed out."""
    instance = CentralOrchestrator.__new__(CentralOrchestrator)
    orchestrator_module._task_store.clear()
    monkeypatch.setattr(instance, "_load_employee_task", lambda task_id: None)
    monkeypatch.setattr(instance, "_load_all_employee_tasks", lambda: [])
    monkeypatch.setattr(instance, "_save_employee_task", lambda record: True)
    yield instance
    orchestrator_module._task_store.clear()


# -- Agent 06 ----------------------------------------------------------------

def test_agent_metadata():
    agent = Agent06()
    assert agent.agent_id == "agent_06"
    assert agent.implementation_status == "ready"
    assert "action_item_extraction" in agent.capabilities


def test_validate_input():
    agent = Agent06()
    assert agent.validate_input({"transcript": "A meeting transcript."}) is True
    assert agent.validate_input({}) is False
    assert agent.validate_input({"transcript": ""}) is False
    assert agent.validate_input("not a dict") is False


def test_kilo_not_configured(monkeypatch):
    class NotConfigured:
        def is_configured(self):
            return False

    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client", lambda: NotConfigured()
    )
    result = Agent06().execute({"transcript": "A meeting transcript."})
    assert result["result"] == "not_configured"
    assert result["implemented"] is False


def test_successful_analysis(monkeypatch):
    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient(json.dumps(SAMPLE_ANALYSIS)),
    )
    monkeypatch.setattr(
        "app.agents.agent_06.agent.save_meeting", lambda **kwargs: 7
    )
    result = Agent06().execute({"transcript": "A meeting transcript."})
    assert result["result"] == "success"
    assert result["implemented"] is True
    assert result["meeting_id"] == 7
    assert result["meeting_saved"] is True
    assert result["analysis"]["action_items"][0]["employee_name"] == "Ahmed"


def test_markdown_fenced_response_is_accepted(monkeypatch):
    fenced = "```json\n" + json.dumps(SAMPLE_ANALYSIS) + "\n```"
    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient(fenced),
    )
    monkeypatch.setattr(
        "app.agents.agent_06.agent.save_meeting", lambda **kwargs: 1
    )
    result = Agent06().execute({"transcript": "A meeting transcript."})
    assert result["result"] == "success"


def test_not_configured_is_not_a_fake_completed_task(monkeypatch):
    class NotConfigured:
        def is_configured(self):
            return False

    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client", lambda: NotConfigured()
    )
    result = build_graph().invoke(
        {
            "task_id": "test_agent_06_not_configured",
            "agent_id": "agent_06",
            "input": {"transcript": "A meeting transcript."},
            "status": "submitted",
            "error": None,
            "history": [],
            "current_step": "submitted",
            "permission_checked": False,
            "registration_checked": False,
        }
    )
    assert result["status"] == "pending_configuration"
    assert result["output"]["implemented"] is False


def test_invalid_kilo_response(monkeypatch):
    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient("This is not valid JSON"),
    )
    result = Agent06().execute({"transcript": "A meeting transcript."})
    assert result["result"] == "error"


def test_incomplete_analysis(monkeypatch):
    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient('{"summary": "Only a summary"}'),
    )
    result = Agent06().execute({"transcript": "A meeting transcript."})
    assert result["result"] == "error"


def test_save_failure_is_reported_not_hidden(monkeypatch):
    def fail(**kwargs):
        raise RuntimeError("db down")

    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient(json.dumps(SAMPLE_ANALYSIS)),
    )
    monkeypatch.setattr("app.agents.agent_06.agent.save_meeting", fail)
    result = Agent06().execute({"transcript": "A meeting transcript."})
    assert result["result"] == "success"
    assert result["meeting_saved"] is False
    assert "db down" in result["meeting_save_error"]


# -- Employee task creation --------------------------------------------------

def test_create_action_tasks(orchestrator_instance, monkeypatch):
    sent = []

    def fake_email(**kwargs):
        sent.append(kwargs)
        return {"success": True, "message": "Email sent."}

    monkeypatch.setattr(orchestrator_module, "send_task_email", fake_email)
    task_ids = orchestrator_instance._create_action_tasks(
        parent_task_id="parent_1",
        analysis=SAMPLE_ANALYSIS,
        employee_emails={"Ahmed": "ahmed@example.com"},
    )
    assert len(task_ids) == 1
    task = orchestrator_instance.get_task(task_ids[0])
    assert task["title"] == SAMPLE_ANALYSIS["action_items"][0]["title"]
    assert task["employee_name"] == "Ahmed"
    assert task["employee_email"] == "ahmed@example.com"
    assert task["employee_status"] == "Unread"
    assert task["notification_status"] == "sent"
    assert len(sent) == 1


def test_create_action_task_without_email(orchestrator_instance, monkeypatch):
    def unexpected(**kwargs):
        pytest.fail("No email should be sent without an employee email")

    monkeypatch.setattr(orchestrator_module, "send_task_email", unexpected)
    task_ids = orchestrator_instance._create_action_tasks(
        parent_task_id="parent_2",
        analysis=SAMPLE_ANALYSIS,
        employee_emails={},
    )
    task = orchestrator_instance.get_task(task_ids[0])
    assert task["notification_status"] == "missing_employee_email"
    assert task["employee_email"] is None


def test_create_action_tasks_handles_persistence_failure(
    orchestrator_instance, monkeypatch
):
    monkeypatch.setattr(
        orchestrator_instance, "_save_employee_task", lambda record: False
    )
    monkeypatch.setattr(
        orchestrator_module,
        "send_task_email",
        lambda **kwargs: pytest.fail("Must not email an unsaved task"),
    )
    assert (
        orchestrator_instance._create_action_tasks(
            parent_task_id="p", analysis=SAMPLE_ANALYSIS, employee_emails={}
        )
        == []
    )


# -- Status tracking ---------------------------------------------------------

def test_update_task_status(orchestrator_instance):
    task_id = "employee_task_123"
    orchestrator_module._task_store[task_id] = {
        "task_id": task_id,
        "task_type": "employee_action_item",
        "employee_status": "Unread",
        "employee_comment": None,
        "employee_history": [],
    }
    orchestrator_instance.update_task_status(task_id, "Read")
    result = orchestrator_instance.update_task_status(
        task_id, "Accepted", "I will complete this."
    )
    assert result["employee_status"] == "Accepted"
    assert result["employee_comment"] == "I will complete this."
    assert [h["status"] for h in result["employee_history"]] == [
        "Read",
        "Accepted",
    ]


def test_update_task_rejects_invalid_status(orchestrator_instance):
    task_id = "employee_task_456"
    orchestrator_module._task_store[task_id] = {
        "task_id": task_id,
        "task_type": "employee_action_item",
        "employee_status": "Unread",
        "employee_history": [],
    }
    with pytest.raises(ValidationError):
        orchestrator_instance.update_task_status(task_id, "Unknown")


def test_update_task_rejects_invalid_transition(orchestrator_instance):
    task_id = "employee_task_789"
    orchestrator_module._task_store[task_id] = {
        "task_id": task_id,
        "task_type": "employee_action_item",
        "employee_status": "Unread",
        "employee_history": [],
    }
    with pytest.raises(ValidationError):
        orchestrator_instance.update_task_status(task_id, "Completed")


def test_update_status_for_non_employee_task(orchestrator_instance):
    task_id = "parent_1"
    orchestrator_module._task_store[task_id] = {
        "task_id": task_id,
        "task_type": "meeting_execution",
        "employee_status": None,
    }
    with pytest.raises(ValidationError):
        orchestrator_instance.update_task_status(task_id, "Accepted")


def test_update_task_not_found(orchestrator_instance):
    assert (
        orchestrator_instance.update_task_status("missing", "Read") is None
    )


# -- Listing and statistics --------------------------------------------------

def test_list_employee_tasks(orchestrator_instance):
    orchestrator_module._task_store.update(
        {
            "task_1": {"task_id": "task_1", "task_type": "employee_action_item"},
            "task_2": {"task_id": "task_2", "task_type": "meeting_execution"},
        }
    )
    tasks = orchestrator_instance.list_employee_tasks()
    assert [t["task_id"] for t in tasks] == ["task_1"]


def test_employee_task_statistics(orchestrator_instance):
    orchestrator_module._task_store.update(
        {
            "t1": {
                "task_id": "t1",
                "task_type": "employee_action_item",
                "employee_status": "Unread",
            },
            "t2": {
                "task_id": "t2",
                "task_type": "employee_action_item",
                "employee_status": "Accepted",
            },
            "t3": {
                "task_id": "t3",
                "task_type": "employee_action_item",
                "employee_status": "Completed",
            },
            "t4": {"task_id": "t4", "task_type": "meeting_execution"},
        }
    )
    stats = orchestrator_instance.get_employee_task_statistics()
    assert stats["total_tasks"] == 3
    assert stats["unread_tasks"] == 1
    assert stats["accepted_tasks"] == 1
    assert stats["completed_tasks"] == 1
    assert stats["pending_tasks"] == 2


# -- Full workflow through the graph ----------------------------------------

def test_full_workflow(monkeypatch):
    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient(json.dumps(SAMPLE_ANALYSIS)),
    )
    monkeypatch.setattr(
        "app.agents.agent_06.agent.save_meeting", lambda **kwargs: 11
    )
    monkeypatch.setattr(
        orchestrator_module, "get_meeting", lambda meeting_id: dict(SAMPLE_ANALYSIS)
    )
    sent = []
    monkeypatch.setattr(
        orchestrator_module,
        "send_task_email",
        lambda **kwargs: sent.append(kwargs) or {"success": True},
    )

    orchestrator = CentralOrchestrator.__new__(CentralOrchestrator)
    orchestrator._graph = orchestrator_module.build_graph()
    orchestrator._initialized = True
    orchestrator._database_available = True
    monkeypatch.setattr(orchestrator, "_save_employee_task", lambda record: True)
    monkeypatch.setattr(orchestrator, "_load_all_employee_tasks", lambda: [])
    monkeypatch.setattr(orchestrator, "_load_employee_task", lambda task_id: None)

    orchestrator_module._task_store.clear()
    try:
        result = orchestrator.submit_task(
            agent_id="agent_06",
            input={
                "transcript": "Ahmed will prepare the launch report by Friday.",
                "employee_emails": {"Ahmed": "ahmed@example.com"},
            },
        )
        assert result["status"] == "completed"
        assert result["output"]["result"] == "success"
        assert len(result["action_tasks"]) == 1
        employee_task = orchestrator.get_task(result["action_tasks"][0])
        assert employee_task["employee_name"] == "Ahmed"
        assert employee_task["notification_status"] == "sent"
        assert len(sent) == 1
    finally:
        orchestrator_module._task_store.clear()
