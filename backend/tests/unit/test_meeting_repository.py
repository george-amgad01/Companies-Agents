"""Persistence tests for the Meeting Agent repository (temporary SQLite)."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import app.repositories.meeting_repository as repository_module
from app.repositories.meeting_repository import MeetingRepository


ANALYSIS = {
    "summary": "Meeting summary.",
    "decisions": [
        {"description": "A decision.", "evidence": "Stated in the meeting."}
    ],
    "action_items": [
        {
            "title": "Write the report.",
            "employee_name": "Ahmed",
            "deadline": "Friday",
            "confidence": "high",
            "evidence": "Ahmed will write the report.",
        }
    ],
}


@pytest.fixture
def repo(monkeypatch, tmp_path):
    db_path = (tmp_path / "meeting_agent_test.db").as_posix()
    monkeypatch.setenv("MEETING_AGENT_DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("MEETING_AGENT_ALLOW_SQLITE_FALLBACK", "false")
    monkeypatch.setattr(repository_module, "_repository", None)
    repository = MeetingRepository()
    repository.init_schema()
    yield repository
    monkeypatch.setattr(repository_module, "_repository", None)


def test_save_and_get_meeting(repo):
    meeting_id = repo.save_meeting("Ahmed will write the report.", ANALYSIS)
    assert isinstance(meeting_id, int)

    meeting = repo.get_meeting(meeting_id)
    assert meeting is not None
    assert meeting["summary"] == ANALYSIS["summary"]
    assert meeting["decisions"][0]["description"] == "A decision."
    assert meeting["action_items"][0]["employee_name"] == "Ahmed"


def test_get_missing_meeting(repo):
    assert repo.get_meeting(999) is None


def test_employee_task_crud(repo):
    meeting_id = repo.save_meeting("Transcript.", ANALYSIS)
    meeting = repo.get_meeting(meeting_id)
    action_item_id = meeting["action_items"][0]["id"]

    record = {
        "task_id": "task_repo_1",
        "parent_task_id": "parent_1",
        "meeting_action_item_id": action_item_id,
        "task_type": "employee_action_item",
        "title": "Write the report.",
        "employee_name": "Ahmed",
        "employee_email": "ahmed@example.com",
        "employee_status": "Unread",
        "employee_history": [],
        "notification_status": "sent",
        "normalized_deadline": "2026-12-18T23:59:59+00:00",
    }
    assert repo.save_employee_task(record) is True

    loaded = repo.get_employee_task("task_repo_1")
    assert loaded is not None
    assert loaded["title"] == "Write the report."
    assert loaded["meeting_action_item_id"] == action_item_id
    assert loaded["employee_status"] == "Unread"
    assert loaded["normalized_deadline"].startswith("2026-12-18")

    record["employee_status"] = "Accepted"
    assert repo.save_employee_task(record) is True
    assert repo.get_employee_task("task_repo_1")["employee_status"] == "Accepted"

    tasks = repo.list_employee_tasks()
    assert [task["task_id"] for task in tasks] == ["task_repo_1"]

    assert repo.status()["schema_ready"] is True


def test_module_wrappers_use_singleton(repo, monkeypatch):
    monkeypatch.setattr(
        repository_module, "_repository", repo
    )
    meeting_id = repository_module.save_meeting("Transcript.", ANALYSIS)
    assert repository_module.get_meeting(meeting_id)["summary"] == ANALYSIS["summary"]
