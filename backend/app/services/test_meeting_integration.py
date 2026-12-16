from app.repositories.meeting_repository import (
    save_meeting,
    get_meeting,
)

from app.orchestration.orchestrator import (
    CentralOrchestrator,
)

analysis = {
    "summary": "Integration test meeting.",
    "decisions": [],
    "action_items": [
        {
            "title": "Prepare integration report",
            "employee_name": "Test Employee",
            "deadline": "Friday",
            "confidence": "high",
            "evidence": "Prepare the report by Friday."
        }
    ]
}

orchestrator = CentralOrchestrator()

# Save Karen's meeting
meeting_id = save_meeting(
    "Test Employee will prepare the report by Friday.",
    analysis
)

assert meeting_id is not None
print("PASS: Meeting saved")

# Retrieve saved action items
meeting = get_meeting(meeting_id)

assert meeting is not None
action_item_id = meeting["action_items"][0]["id"]

print("PASS: Action item retrieved")
print("Action Item ID:", action_item_id)

# Create Nour's employee tasks
task_ids = orchestrator._create_action_tasks(
    parent_task_id="integration_test",
    analysis=meeting,
    employee_emails={},
    meeting_date="2026-12-07"
)

assert len(task_ids) == 1
print("PASS: Employee task created")

# Verify database relationship
task = orchestrator.get_task(task_ids[0])

assert task["meeting_action_item_id"] == action_item_id

print("PASS: Employee task linked to original action item")

assert task["title"] == analysis["action_items"][0]["title"]
assert task["employee_name"] == "Test Employee"
assert task["deadline"] == "Friday"

print("PASS: Action item data preserved")

print("Meeting ID:", meeting_id)
print("Employee Task ID:", task_ids[0])
print("ALL INTEGRATION CHECKS PASSED")