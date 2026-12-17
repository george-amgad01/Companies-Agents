"""Reminder and overdue-task behavior tests."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.orchestration import orchestrator as orchestrator_module
from app.orchestration.orchestrator import CentralOrchestrator


@pytest.fixture
def orchestrator_instance(monkeypatch):
    instance = CentralOrchestrator.__new__(CentralOrchestrator)
    orchestrator_module._task_store.clear()
    yield instance
    orchestrator_module._task_store.clear()


def _overdue_task(task_id="overdue_1", **overrides):
    deadline = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    task = {
        "task_id": task_id,
        "task_type": "employee_action_item",
        "title": "Overdue task",
        "employee_name": "Ahmed",
        "employee_email": "ahmed@example.com",
        "employee_status": "In Progress",
        "deadline": deadline,
        "normalized_deadline": deadline,
        "task_url": "http://localhost:5173/#/tasks/overdue_1",
        "employee_history": [],
    }
    task.update(overrides)
    return task


def test_overdue_reminder_is_sent_once(orchestrator_instance, monkeypatch):
    task = _overdue_task()
    monkeypatch.setattr(
        orchestrator_instance, "list_employee_tasks", lambda: [task]
    )
    monkeypatch.setattr(
        orchestrator_instance, "_save_employee_task", lambda record: True
    )
    sent = []

    def fake_email(**kwargs):
        sent.append(kwargs)
        return {"success": True, "message": "Mock reminder sent"}

    monkeypatch.setattr(
        orchestrator_module, "send_task_reminder_email", fake_email
    )

    first = orchestrator_instance.send_due_task_reminders()
    assert first["due_count"] == 1
    assert first["reminders_sent"] == 1

    second = orchestrator_instance.send_due_task_reminders()
    assert second["reminders_sent"] == 0
    assert len(sent) == 1
    assert any(
        entry.get("event") == "deadline_reminder_sent"
        for entry in task["employee_history"]
    )


def test_completed_task_is_not_reminded(orchestrator_instance, monkeypatch):
    task = _overdue_task(employee_status="Completed")
    monkeypatch.setattr(
        orchestrator_instance, "list_employee_tasks", lambda: [task]
    )
    monkeypatch.setattr(
        orchestrator_module,
        "send_task_reminder_email",
        lambda **kwargs: pytest.fail("Completed task must not be reminded"),
    )
    result = orchestrator_instance.send_due_task_reminders()
    assert result["due_count"] == 0
    assert result["reminders_sent"] == 0


def test_unresolved_deadline_is_skipped(orchestrator_instance, monkeypatch):
    task = _overdue_task(deadline="sometime later", normalized_deadline=None)
    monkeypatch.setattr(
        orchestrator_instance, "list_employee_tasks", lambda: [task]
    )
    result = orchestrator_instance.send_due_task_reminders()
    assert result["reminders_sent"] == 0
    assert any(
        item["reason"] == "unresolved_deadline"
        for item in result["skipped_tasks"]
    )


def test_missing_email_is_skipped(orchestrator_instance, monkeypatch):
    task = _overdue_task(employee_email=None)
    monkeypatch.setattr(
        orchestrator_instance, "list_employee_tasks", lambda: [task]
    )
    result = orchestrator_instance.send_due_task_reminders()
    assert result["reminders_sent"] == 0
    assert any(
        item["reason"] == "missing_employee_name_or_email"
        for item in result["skipped_tasks"]
    )


def test_failed_email_is_counted(orchestrator_instance, monkeypatch):
    task = _overdue_task()
    monkeypatch.setattr(
        orchestrator_instance, "list_employee_tasks", lambda: [task]
    )
    monkeypatch.setattr(
        orchestrator_module,
        "send_task_reminder_email",
        lambda **kwargs: {"success": False, "message": "SMTP down"},
    )
    result = orchestrator_instance.send_due_task_reminders()
    assert result["reminders_sent"] == 0
    assert result["reminders_failed"] == 1


def test_statistics_count_overdue_tasks(orchestrator_instance, monkeypatch):
    overdue = _overdue_task("overdue_stats")
    future_deadline = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    future = _overdue_task(
        "future_stats",
        deadline=future_deadline,
        normalized_deadline=future_deadline,
    )
    monkeypatch.setattr(
        orchestrator_instance, "list_employee_tasks", lambda: [overdue, future]
    )
    stats = orchestrator_instance.get_employee_task_statistics()
    assert stats["total_tasks"] == 2
    assert stats["pending_tasks"] == 2
    assert stats["overdue_tasks"] == 1
    assert stats["unknown_deadline_tasks"] == 0
