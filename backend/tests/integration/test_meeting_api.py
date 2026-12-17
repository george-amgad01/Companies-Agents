"""API endpoint tests for Meeting Agent task management."""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app import create_app
from app.core.exceptions import ValidationError


class FakeOrchestrator:
    def __init__(self):
        self.updated = None
        self.reminders_run = False

    def submit_task(self, **kwargs):
        return {
            "task_id": "task_api_1",
            "agent_id": kwargs["agent_id"],
            "status": "completed",
            "output": {"result": "success"},
            "error": None,
            "action_tasks": ["action_1"],
        }

    def get_task(self, task_id):
        return {"task_id": task_id, "task_type": "employee_action_item"}

    def list_tasks(self):
        return [{"task_id": "task_api_1"}]

    def list_employee_tasks(self):
        return [{"task_id": "action_1", "task_type": "employee_action_item"}]

    def get_employee_task_statistics(self):
        return {"total_tasks": 1, "unread_tasks": 1}

    def update_task_status(self, **kwargs):
        if kwargs["task_id"] == "missing":
            return None
        self.updated = kwargs
        return {"task_id": kwargs["task_id"], "employee_status": kwargs["new_status"]}

    def send_due_task_reminders(self):
        self.reminders_run = True
        return {"due_count": 1, "reminders_sent": 1}


class FakeRepository:
    def init_schema(self):
        return None


@pytest.fixture
def api(monkeypatch):
    fake = FakeOrchestrator()
    monkeypatch.setattr(
        "app.orchestration.orchestrator.get_orchestrator", lambda: fake
    )
    monkeypatch.setattr(
        "app.repositories.email_repository.get_email_repository",
        lambda: FakeRepository(),
    )
    monkeypatch.setattr(
        "app.repositories.meeting_repository.get_meeting_repository",
        lambda: FakeRepository(),
    )
    app = create_app()
    monkeypatch.setattr(
        "app.api.routes.tasks.get_orchestrator", lambda: fake
    )
    return app.test_client(), fake


def test_submit_task_returns_action_tasks(api):
    client, _ = api
    response = client.post(
        "/api/tasks",
        data=json.dumps(
            {"agent_id": "agent_06", "input": {"transcript": "A meeting."}}
        ),
        content_type="application/json",
    )
    assert response.status_code == 202
    body = response.get_json()
    assert body["success"] is True
    assert body["action_tasks"] == ["action_1"]


def test_list_employee_tasks(api):
    client, _ = api
    response = client.get("/api/tasks/employee")
    assert response.status_code == 200
    body = response.get_json()
    assert body["count"] == 1
    assert body["tasks"][0]["task_id"] == "action_1"


def test_task_statistics(api):
    client, _ = api
    response = client.get("/api/tasks/statistics")
    assert response.status_code == 200
    assert response.get_json()["statistics"]["total_tasks"] == 1


def test_update_task_status(api):
    client, fake = api
    response = client.patch(
        "/api/tasks/action_1/status",
        data=json.dumps({"status": "Accepted", "comment": "Will do."}),
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response.get_json()["success"] is True
    assert fake.updated["new_status"] == "Accepted"


def test_update_task_status_validation_errors(api):
    client, _ = api
    invalid = client.patch(
        "/api/tasks/action_1/status",
        data=json.dumps({"status": "Bogus"}),
        content_type="application/json",
    )
    assert invalid.status_code == 400
    assert invalid.get_json()["error"] == "invalid_status"

    not_object = client.patch(
        "/api/tasks/action_1/status", data="[]", content_type="application/json"
    )
    assert not_object.status_code == 400

    bad_comment = client.patch(
        "/api/tasks/action_1/status",
        data=json.dumps({"status": "Read", "comment": 42}),
        content_type="application/json",
    )
    assert bad_comment.status_code == 400
    assert bad_comment.get_json()["error"] == "invalid_comment"


def test_update_task_status_not_found(api):
    client, _ = api
    response = client.patch(
        "/api/tasks/missing/status",
        data=json.dumps({"status": "Read"}),
        content_type="application/json",
    )
    assert response.status_code == 404


def test_run_task_reminders(api):
    client, fake = api
    response = client.post("/api/tasks/reminders/run")
    assert response.status_code == 200
    assert response.get_json()["reminders"]["reminders_sent"] == 1
    assert fake.reminders_run is True


def test_validation_error_is_translated(api, monkeypatch):
    client, _ = api

    def reject(**kwargs):
        raise ValidationError("Invalid employee task status: Bogus")

    monkeypatch.setattr(
        "app.api.routes.tasks.get_orchestrator",
        lambda: type("O", (), {"update_task_status": staticmethod(reject)})(),
    )
    response = client.patch(
        "/api/tasks/action_1/status",
        data=json.dumps({"status": "Read"}),
        content_type="application/json",
    )
    assert response.status_code == 400
    assert response.get_json()["success"] is False
