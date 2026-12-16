"""Unit tests for Meeting Agent and Employee Task Tracking."""

import json
import os
import sys

import pytest

sys.path.insert(
    0,
    os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..")
    )
)

from app.agents.agent_06.agent import Agent06
from app.orchestration import orchestrator as orchestrator_module
from app.orchestration.orchestrator import CentralOrchestrator
from app.core.exceptions import ValidationError


# ==================================================
# Meeting Agent Tests
# ==================================================

def test_meeting_agent_validate_valid_input():
    agent = Agent06()

    valid_input = {
        "transcript": "The team agreed to launch the project next week."
    }

    assert agent.validate_input(valid_input) is True


def test_meeting_agent_validate_invalid_input():
    agent = Agent06()

    assert agent.validate_input({}) is False
    assert agent.validate_input({"transcript": ""}) is False
    assert agent.validate_input("not a dictionary") is False


def test_meeting_agent_kilo_not_configured(monkeypatch):
    agent = Agent06()

    class FakeKiloClient:
        def is_configured(self):
            return False

    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient()
    )

    result = agent.execute({
        "transcript": "The team agreed to launch the project next week."
    })

    assert result["result"] == "not_configured"
    assert result["implemented"] is False


def test_meeting_agent_successful_analysis(monkeypatch):
    agent = Agent06()

    analysis = {
        "summary": "The team discussed the project launch.",
        "decisions": [
            {
                "description": "Launch the project next week.",
                "evidence": "We agreed to launch the project next week."
            }
        ],
        "action_items": [
            {
                "title": "Prepare the launch report.",
                "employee_name": "Ahmed",
                "deadline": "Friday",
                "confidence": "high",
                "evidence": "Ahmed will prepare the launch report by Friday."
            }
        ]
    }

    class FakeKiloClient:
        def is_configured(self):
            return True

        def chat(self, **kwargs):
            return {
                "status": "success",
                "content": json.dumps(analysis),
                "model": "test-model"
            }

    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient()
    )

    result = agent.execute({
        "transcript": (
            "We agreed to launch the project next week. "
            "Ahmed will prepare the launch report by Friday."
        )
    })

    assert result["result"] == "success"
    assert result["analysis"]["summary"] == analysis["summary"]
    assert len(result["analysis"]["decisions"]) == 1
    assert result["analysis"]["action_items"][0]["employee_name"] == "Ahmed"


def test_meeting_agent_invalid_kilo_response(monkeypatch):
    agent = Agent06()

    class FakeKiloClient:
        def is_configured(self):
            return True

        def chat(self, **kwargs):
            return {
                "status": "success",
                "content": "This is not valid JSON",
                "model": "test-model"
            }

    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient()
    )

    result = agent.execute({
        "transcript": "The team discussed the project."
    })

    assert result["result"] == "error"


def test_meeting_agent_incomplete_analysis(monkeypatch):
    agent = Agent06()

    class FakeKiloClient:
        def is_configured(self):
            return True

        def chat(self, **kwargs):
            return {
                "status": "success",
                "content": '{"summary": "Meeting summary"}',
                "model": "test-model"
            }

    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient()
    )

    result = agent.execute({
        "transcript": "The team discussed the project."
    })

    assert result["result"] == "error"


# ==================================================
# Employee Task Tracking Tests
# ==================================================

@pytest.fixture
def orchestrator_instance(monkeypatch):
    """Create an isolated orchestrator for unit tests."""

    instance = CentralOrchestrator.__new__(CentralOrchestrator)

    orchestrator_module._task_store.clear()

    monkeypatch.setattr(
        instance,
        "_load_employee_task",
        lambda task_id: None,
    )

    monkeypatch.setattr(
        instance,
        "_load_all_employee_tasks",
        lambda: [],
    )

    monkeypatch.setattr(
        instance,
        "_save_employee_task",
        lambda record: True,
    )

    yield instance

    orchestrator_module._task_store.clear()

@pytest.fixture
def sample_analysis():
    return {
        "summary": "Project meeting summary.",
        "action_items": [
            {
                "title": "Prepare the launch report.",
                "employee_name": "Ahmed",
                "deadline": "Friday",
                "confidence": "high",
                "evidence": "Ahmed will prepare the launch report."
            },
            {
                "title": "Review the security checklist.",
                "employee_name": "Sara",
                "deadline": "Sunday",
                "confidence": "medium",
                "evidence": "Sara will review the security checklist."
            }
        ]
    }


def test_create_individual_employee_tasks(
    orchestrator_instance,
    sample_analysis,
    monkeypatch
):
    sent_emails = []

    def fake_send_email(**kwargs):
        sent_emails.append(kwargs)

        return {
            "success": True,
            "message": "Email sent successfully."
        }

    monkeypatch.setattr(
        orchestrator_module,
        "send_task_email",
        fake_send_email
    )

    task_ids = orchestrator_instance._create_action_tasks(
        parent_task_id="parent_123",
        analysis=sample_analysis,
        employee_emails={
            "Ahmed": "ahmed@example.com",
            "Sara": "sara@example.com"
        }
    )

    assert len(task_ids) == 2
    assert task_ids[0] != task_ids[1]

    first_task = orchestrator_instance.get_task(task_ids[0])
    second_task = orchestrator_instance.get_task(task_ids[1])

    assert first_task["title"] == "Prepare the launch report."
    assert first_task["employee_name"] == "Ahmed"
    assert first_task["employee_email"] == "ahmed@example.com"

    assert second_task["title"] == "Review the security checklist."
    assert second_task["employee_name"] == "Sara"
    assert second_task["employee_email"] == "sara@example.com"

    assert first_task["parent_task_id"] == "parent_123"
    assert second_task["parent_task_id"] == "parent_123"

    assert first_task["employee_status"] == "Unread"
    assert second_task["employee_status"] == "Unread"

    assert first_task["notification_status"] == "sent"
    assert second_task["notification_status"] == "sent"

    assert len(sent_emails) == 2


def test_task_created_without_employee_email(
    orchestrator_instance,
    sample_analysis,
    monkeypatch
):
    def fake_send_email(**kwargs):
        pytest.fail("Email should not be sent without an employee email.")

    monkeypatch.setattr(
        orchestrator_module,
        "send_task_email",
        fake_send_email
    )

    task_ids = orchestrator_instance._create_action_tasks(
        parent_task_id="parent_123",
        analysis=sample_analysis,
        employee_emails={}
    )

    assert len(task_ids) == 2

    task = orchestrator_instance.get_task(task_ids[0])

    assert task["employee_email"] is None
    assert task["employee_status"] == "Unread"
    assert task["notification_status"] == "missing_employee_email"


def test_update_employee_task_status(orchestrator_instance):
    task_id = "employee_task_123"

    orchestrator_module._task_store[task_id] = {
        "task_id": task_id,
        "task_type": "employee_action_item",
        "employee_status": "Unread",
        "employee_comment": None,
        "employee_history": []
    }

    orchestrator_instance.update_task_status(
        task_id=task_id,
        new_status="Read"
    )

    result = orchestrator_instance.update_task_status(
        task_id=task_id,
        new_status="Accepted",
        comment="I will complete this task."
    )

    assert result["employee_status"] == "Accepted"
    assert result["employee_comment"] == "I will complete this task."

    assert len(result["employee_history"]) == 2
    assert result["employee_history"][0]["status"] == "Read"
    assert result["employee_history"][1]["status"] == "Accepted"
    assert result["employee_history"][1]["comment"] == "I will complete this task."
def test_update_task_with_invalid_status(orchestrator_instance):
    task_id = "employee_task_456"

    orchestrator_module._task_store[task_id] = {
        "task_id": task_id,
        "task_type": "employee_action_item",
        "employee_status": "Unread",
        "employee_history": []
    }

    with pytest.raises(ValidationError):
        orchestrator_instance.update_task_status(
            task_id=task_id,
            new_status="Unknown Status"
        )


def test_update_status_for_non_employee_task(orchestrator_instance):
    task_id = "parent_task_123"

    orchestrator_module._task_store[task_id] = {
        "task_id": task_id,
        "task_type": "meeting_execution",
        "employee_status": None
    }

    with pytest.raises(ValidationError):
        orchestrator_instance.update_task_status(
            task_id=task_id,
            new_status="Accepted"
        )


def test_employee_task_statistics(orchestrator_instance):
    orchestrator_module._task_store.update({
        "task_1": {
            "task_id": "task_1",
            "task_type": "employee_action_item",
            "employee_status": "Unread"
        },
        "task_2": {
            "task_id": "task_2",
            "task_type": "employee_action_item",
            "employee_status": "Accepted"
        },
        "task_3": {
            "task_id": "task_3",
            "task_type": "employee_action_item",
            "employee_status": "Completed"
        },
        "task_4": {
            "task_id": "task_4",
            "task_type": "meeting_execution",
            "employee_status": None
        }
    })

    statistics = (
        orchestrator_instance.get_employee_task_statistics()
    )

    assert statistics["total_tasks"] == 3
    assert statistics["unread_tasks"] == 1
    assert statistics["accepted_tasks"] == 1
    assert statistics["completed_tasks"] == 1
    assert statistics["rejected_tasks"] == 0
    assert statistics["in_progress_tasks"] == 0


def test_list_employee_tasks(orchestrator_instance):
    orchestrator_module._task_store.update({
        "task_1": {
            "task_id": "task_1",
            "task_type": "employee_action_item"
        },
        "task_2": {
            "task_id": "task_2",
            "task_type": "meeting_execution"
        }
    })

    tasks = orchestrator_instance.list_employee_tasks()

    assert len(tasks) == 1
    assert tasks[0]["task_id"] == "task_1"


# ==================================================
# Full Workflow Integration Test
# ==================================================

def test_agent_06_full_workflow_integration(monkeypatch):
    """Test meeting analysis through the graph and employee task creation."""

    analysis = {
        "summary": "The team discussed the project.",
        "decisions": [
            {
                "description": "Launch the project next week.",
                "evidence": "We agreed to launch next week."
            }
        ],
        "action_items": [
            {
                "title": "Prepare the launch report.",
                "employee_name": "Ahmed",
                "deadline": "Friday",
                "confidence": "high",
                "evidence": "Ahmed will prepare the report by Friday."
            }
        ]
    }

    class FakeKiloClient:
        def is_configured(self):
            return True

        def chat(self, **kwargs):
            return {
                "status": "success",
                "content": json.dumps(analysis),
                "model": "integration-test-model"
            }

    sent_emails = []

    def fake_send_email(**kwargs):
        sent_emails.append(kwargs)

        return {
            "success": True,
            "message": "Mock email sent."
        }

    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client",
        lambda: FakeKiloClient()
    )

    monkeypatch.setattr(
        orchestrator_module,
        "send_task_email",
        fake_send_email
    )

    # Temporarily enable execution only for this test.
    monkeypatch.setattr(
        Agent06,
        "implementation_status",
        "ready"
    )

    orchestrator_module._task_store.clear()

    try:
        orchestrator = CentralOrchestrator()

        result = orchestrator.submit_task(
            agent_id="agent_06",
            input={
                "transcript": (
                    "We agreed to launch next week. "
                    "Ahmed will prepare the report by Friday."
                ),
                "employee_emails": {
                    "Ahmed": "ahmed@example.com"
                }
            }
        )

        assert result["status"] == "completed"
        assert result["output"]["result"] == "success"

        assert len(result["action_tasks"]) == 1

        employee_task = orchestrator.get_task(
            result["action_tasks"][0]
        )

        assert employee_task["title"] == "Prepare the launch report."
        assert employee_task["employee_name"] == "Ahmed"
        assert employee_task["employee_email"] == "ahmed@example.com"
        assert employee_task["employee_status"] == "Unread"
        assert employee_task["notification_status"] == "sent"

        assert len(sent_emails) == 1

    finally:
        orchestrator_module._task_store.clear()