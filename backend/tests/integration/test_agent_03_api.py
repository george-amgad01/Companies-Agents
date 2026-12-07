"""HTTP-level API integration tests for Agent 03 (Customer Complaints)."""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app import create_app
from app.agents.agent_03.tools import reset_complaint_store


@pytest.fixture(autouse=True)
def clean_complaint_store():
    reset_complaint_store()
    yield
    reset_complaint_store()


def test_http_submit_transition_and_approval_lifecycle_with_redaction():
    app = create_app()
    client = app.test_client()

    # Verify /api/agents/agent_03 reflects ready status and catalog sync
    agent_resp = client.get("/api/agents/agent_03")
    assert agent_resp.status_code == 200
    agent_info = agent_resp.get_json()["agent"]
    assert agent_info["implementation_status"] == "ready"
    assert agent_info["permission_requirements"] == []
    assert "complaint_classification" in agent_info["capabilities"]

    # 1) Submit a normal complaint with fake personal data
    fake_name = "Laila Testperson"
    fake_contact = "laila.fake@example.com"
    fake_subject = "Missing order for Laila Testperson"
    fake_message = "My shipment delivery is delayed by 5 days."
    fake_attachment = "laila_invoice_9981.pdf"

    submit_resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_03",
                "input": {
                    "customer_name": fake_name,
                    "customer_contact": fake_contact,
                    "channel": "email",
                    "subject": fake_subject,
                    "message": fake_message,
                    "attachments": [fake_attachment],
                    "date": "2026-12-06",
                },
            }
        ),
        content_type="application/json",
    )
    assert submit_resp.status_code == 202
    submit_data = submit_resp.get_json()
    assert submit_data["success"] is True
    assert submit_data["status"] == "completed"
    complaint_id = submit_data["output"]["complaint_id"]
    assert submit_data["output"]["category"] == "delivery_and_logistics"
    assert submit_data["output"]["status"] == "assigned"
    assert submit_data["output"]["implemented"] is True

    # GET /api/tasks/{id} must never expose complaint text, name, contact, subject, or attachment name
    get_submit = client.get(f"/api/tasks/{submit_data['task_id']}")
    assert get_submit.status_code == 200
    raw_submit_json = get_submit.get_data(as_text=True)
    for sensitive in (fake_name, fake_contact, fake_subject, fake_message, fake_attachment):
        assert sensitive not in raw_submit_json

    task_obj = get_submit.get_json()["task"]
    assert str(task_obj["input"]["message"]).startswith("[redacted:")
    assert str(task_obj["input"]["customer_name"]).startswith("[redacted:")
    assert str(task_obj["input"]["customer_contact"]).startswith("[redacted:")
    assert str(task_obj["input"]["subject"]).startswith("[redacted:")
    assert task_obj["input"]["attachments"] == "[redacted]"
    assert "subject" not in task_obj["output"]
    assert "attachments" not in task_obj["output"]

    # 2) Transition status via POST /api/tasks then GET /api/tasks/{id}
    trans_resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_03",
                "input": {
                    "action": "transition_status",
                    "complaint_id": complaint_id,
                    "target_status": "resolved",
                    "actor": "ops.coordinator",
                    "note": "Carrier confirmed delivery completed.",
                },
            }
        ),
        content_type="application/json",
    )
    assert trans_resp.status_code == 202
    trans_task_id = trans_resp.get_json()["task_id"]

    get_trans = client.get(f"/api/tasks/{trans_task_id}")
    assert get_trans.status_code == 200
    trans_task = get_trans.get_json()["task"]
    assert trans_task["output"]["status"] == "resolved"
    assert trans_task["output"]["status_history"][-1]["note"] == "Carrier confirmed delivery completed."

    # 3) Submit an urgent complaint -> pending_approval -> human approval via HTTP
    urgent_name = "Omar Fakeuser"
    urgent_contact = "omar.fake@example.com"
    urgent_subject = "Smoke from charger"
    urgent_message = "The device emitted smoke and a spark while charging."
    urgent_attachment = "omar_photo.jpg"

    urgent_resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_03",
                "input": {
                    "customer_name": urgent_name,
                    "customer_contact": urgent_contact,
                    "channel": "web",
                    "subject": urgent_subject,
                    "message": urgent_message,
                    "attachments": [urgent_attachment],
                },
            }
        ),
        content_type="application/json",
    )
    assert urgent_resp.status_code == 202
    urgent_out = urgent_resp.get_json()["output"]
    urgent_cid = urgent_out["complaint_id"]
    assert urgent_out["status"] == "pending_approval"
    assert urgent_out["escalation_required"] is True

    get_urgent = client.get(f"/api/tasks/{urgent_resp.get_json()['task_id']}")
    assert get_urgent.status_code == 200
    raw_urgent_json = get_urgent.get_data(as_text=True)
    for sensitive in (urgent_name, urgent_contact, urgent_subject, urgent_message, urgent_attachment):
        assert sensitive not in raw_urgent_json

    approval_resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_03",
                "input": {
                    "action": "record_approval",
                    "complaint_id": urgent_cid,
                    "approved_by": "sara.manager",
                    "decision": "approved",
                    "note": "Escalated to safety supervisor for inspection.",
                },
            }
        ),
        content_type="application/json",
    )
    assert approval_resp.status_code == 202
    approval_task_id = approval_resp.get_json()["task_id"]

    get_approval = client.get(f"/api/tasks/{approval_task_id}")
    assert get_approval.status_code == 200
    approval_out = get_approval.get_json()["task"]["output"]
    assert approval_out["status"] == "assigned"
    assert approval_out["approval_record"]["status"] == "approved"
    assert approval_out["approval_record"]["approved_by"] == "sara.manager"
    assert approval_out["approval_record"]["note"] == "Escalated to safety supervisor for inspection."


def test_http_per_agent_redaction_isolation():
    app = create_app()
    client = app.test_client()

    # 1) agent_03 sensitive keys must NOT be redacted for other agents (e.g. agent_01)
    other_resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_01",
                "input": {
                    "message": "Regular email body for agent_01",
                    "customer_name": "Agent01 Contact",
                    "customer_contact": "contact@example.com",
                    "subject": "Weekly update",
                    "attachments": ["report.pdf"],
                },
            }
        ),
        content_type="application/json",
    )
    assert other_resp.status_code == 202
    get_other = client.get(f"/api/tasks/{other_resp.get_json()['task_id']}")
    assert get_other.status_code == 200
    other_input = get_other.get_json()["task"]["input"]
    assert other_input["message"] == "Regular email body for agent_01"
    assert other_input["customer_name"] == "Agent01 Contact"
    assert other_input["customer_contact"] == "contact@example.com"
    assert other_input["subject"] == "Weekly update"
    assert other_input["attachments"] == ["report.pdf"]

    # 2) agent_03 keys must NOT be redacted for agent_04, and agent_04 keys ARE redacted for agent_04
    agent04_resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_04",
                "input": {},
                "metadata": {
                    "message": "Keep visible for agent_04",
                    "customer_name": "Keep visible name",
                    "cv_text": "Must be redacted for agent_04",
                },
            }
        ),
        content_type="application/json",
    )
    assert agent04_resp.status_code == 202
    get_04 = client.get(f"/api/tasks/{agent04_resp.get_json()['task_id']}")
    assert get_04.status_code == 200
    meta_04 = get_04.get_json()["task"]["metadata"]
    assert meta_04["message"] == "Keep visible for agent_04"
    assert meta_04["customer_name"] == "Keep visible name"
    assert str(meta_04["cv_text"]).startswith("[redacted:")

    # 3) agent_04 keys must NOT be redacted for agent_03, while nested agent_03 keys ARE redacted
    agent03_resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_03",
                "input": {
                    "channel": "web",
                    "message": "Top-level complaint message.",
                },
                "metadata": {
                    "cv_text": "Should remain visible for agent_03",
                    "cv_file_base64": "YWJj",
                    "nested": [
                        {
                            "message": "Nested complaint text",
                            "customer_contact": "nested@example.com",
                        }
                    ],
                },
            }
        ),
        content_type="application/json",
    )
    assert agent03_resp.status_code == 202
    get_03 = client.get(f"/api/tasks/{agent03_resp.get_json()['task_id']}")
    assert get_03.status_code == 200
    task_03 = get_03.get_json()["task"]
    assert task_03["metadata"]["cv_text"] == "Should remain visible for agent_03"
    assert task_03["metadata"]["cv_file_base64"] == "YWJj"
    assert str(task_03["metadata"]["nested"][0]["message"]).startswith("[redacted:")
    assert str(task_03["metadata"]["nested"][0]["customer_contact"]).startswith("[redacted:")
