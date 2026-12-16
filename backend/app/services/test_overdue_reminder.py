from unittest.mock import patch
from datetime import datetime, timedelta, timezone

from app.orchestration.orchestrator import CentralOrchestrator

o = CentralOrchestrator.__new__(CentralOrchestrator)

deadline = (
    datetime.now(timezone.utc) - timedelta(days=1)
).isoformat()

task = {
    "task_id": "test_overdue_001",
    "title": "Overdue test task",
    "employee_name": "Test Employee",
    "employee_email": "test@example.com",
    "employee_status": "In Progress",
    "deadline": deadline,
    "normalized_deadline": deadline,
    "task_url": "http://localhost:5173",
    "employee_history": [],
    "task_type": "employee_action_item"
}

with patch.object(
    o, "list_employee_tasks", return_value=[task]
), patch.object(
    o, "_save_employee_task", return_value=True
), patch(
    "app.orchestration.orchestrator.send_task_reminder_email",
    return_value={
        "success": True,
        "message": "Mock reminder sent"
    }
) as mock_email:

    first = o.send_due_task_reminders()

    assert first["due_count"] == 1
    assert first["reminders_sent"] == 1

    print("PASS: Overdue task detected")
    print("PASS: Reminder sent")

    second = o.send_due_task_reminders()

    assert second["reminders_sent"] == 0
    assert mock_email.call_count == 1

    print("PASS: Duplicate reminder prevented")

    assert any(
        event.get("event") == "deadline_reminder_sent"
        for event in task["employee_history"]
    )

    print("PASS: Reminder recorded in history")