"""Integration tests for the Email Agent API and its dashboard contract."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

REPO_ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """A Flask app backed by a throw-away SQLite database."""
    monkeypatch.setenv("EMAIL_AGENT_DATABASE_URL", f"sqlite:///{tmp_path / 'api.db'}")
    monkeypatch.setenv("EMAIL_AGENT_ALLOW_SQLITE_FALLBACK", "false")

    from app.config.settings import get_settings
    from app.repositories import email_repository
    from app.agents.agent_01 import service as service_module

    get_settings.cache_clear()
    email_repository.reset_email_repository()
    service_module.reset_email_service()

    from app import create_app

    app = create_app()
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client

    email_repository.reset_email_repository()
    service_module.reset_email_service()
    get_settings.cache_clear()


def _email(message_id: str = "<api-1@example.com>", subject: str = "Q4 report", body: str = "Please send the Q4 report by tomorrow 10 AM."):
    return {
        "message_id": message_id,
        "sender": "ahmed.samir@niletech.com",
        "sender_name": "Ahmed Samir (Engineering Manager)",
        "recipient": "amged@niletech.com",
        "subject": subject,
        "body": body,
        "received_at": "2026-12-06T09:00:00+00:00",
    }


def test_status_endpoint_reports_agent_and_database(client):
    response = client.get("/api/agents/email/status")
    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True
    assert body["agent"]["agent_id"] == "agent_01"
    assert body["agent"]["implementation_status"] == "ready"
    assert body["agent"]["database"]["reachable"] is True
    assert body["agent"]["llm"]["provider"] == "kilo_gateway"


def test_import_process_and_read_back(client):
    imported = client.post("/api/agents/email/emails", json={"email": _email()})
    assert imported.status_code == 201
    payload = imported.get_json()
    assert payload["imported_count"] == 1
    email_id = payload["imported"][0]

    processed = client.post(f"/api/agents/email/emails/{email_id}/process")
    assert processed.status_code == 200
    stored = processed.get_json()["email"]
    assert stored["processing_status"] == "processed"
    assert stored["priority"] in {"HIGH", "CRITICAL"}
    assert stored["priority_explanation"]
    assert stored["summary"]
    assert stored["engine"] in {"heuristic", "kilo_gateway"}

    detail = client.get(f"/api/agents/email/emails/{email_id}")
    assert detail.status_code == 200
    assert detail.get_json()["email"]["email_id"] == email_id

    summary = client.get(f"/api/agents/email/emails/{email_id}/summary").get_json()
    assert summary["summary"]["short_summary"]
    assert summary["summary"]["required_action"]

    priority = client.get(f"/api/agents/email/emails/{email_id}/priority").get_json()
    assert priority["priority"]["level"] in {"CRITICAL", "HIGH", "MEDIUM", "LOW"}
    assert priority["priority"]["explanation"]
    assert priority["priority"]["confidence"] is not None


def test_duplicate_import_is_skipped(client):
    first = client.post("/api/agents/email/emails", json={"email": _email()})
    second = client.post("/api/agents/email/emails", json={"email": _email()})
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.get_json()["duplicate_count"] == 1
    assert client.get("/api/agents/email/stats").get_json()["stats"]["total_emails"] == 1


def test_invalid_email_returns_400(client):
    response = client.post(
        "/api/agents/email/emails", json={"email": {"sender": "a@b.com", "subject": "", "body": ""}}
    )
    assert response.status_code == 400
    assert response.get_json()["error"] == "validation_error"


def test_missing_email_returns_404(client):
    response = client.get("/api/agents/email/emails/eml_does_not_exist")
    assert response.status_code == 404
    assert response.get_json()["error"] == "email_not_found"


def test_unknown_priority_filter_is_rejected(client):
    response = client.get("/api/agents/email/emails?priority=SUPER")
    assert response.status_code == 400


def test_ranked_list_and_filters(client):
    client.post("/api/agents/email/emails", json={"emails": [
        _email("<crit@example.com>", "Outage: portal down", "Production outage blocks payments. Please confirm the rollback plan by today 5 PM."),
        _email("<news@example.com>", "Weekly digest", "Unsubscribe any time. Promotion inside."),
        _email("<inv@example.com>", "Invoice due in 12 days", "Please confirm receipt of this invoice. Payment is due within 12 days."),
    ]})
    assert client.post("/api/agents/email/process", json={}).status_code == 200

    ranked = client.get("/api/agents/email/ranked").get_json()
    assert ranked["count"] == 3
    assert [item["rank"] for item in ranked["emails"]] == [1, 2, 3]
    assert ranked["emails"][0]["priority"] == "CRITICAL"
    assert ranked["emails"][-1]["priority"] == "LOW"

    only_critical = client.get("/api/agents/email/ranked?priority=CRITICAL").get_json()
    assert only_critical["count"] == 1
    assert only_critical["emails"][0]["priority"] == "CRITICAL"

    search = client.get("/api/agents/email/emails?q=invoice").get_json()
    assert search["count"] == 1
    assert "Invoice" in search["emails"][0]["subject"]


def test_batch_processing_of_named_emails(client):
    imported = client.post("/api/agents/email/emails", json={"emails": [
        _email("<a@example.com>", "One", "Please reply by tomorrow."),
        _email("<b@example.com>", "Two", "Please reply by Friday."),
    ]}).get_json()
    email_ids = imported["imported"]

    batch = client.post("/api/agents/email/process", json={"email_ids": email_ids})
    assert batch.status_code == 200
    assert batch.get_json()["processed_count"] == 2


def test_analyze_endpoint_does_not_persist(client):
    response = client.post("/api/agents/email/analyze", json={"email": _email()})
    assert response.status_code == 200
    analysis = response.get_json()["analysis"]
    assert analysis["summary"]
    assert analysis["priority"]["level"] in {"HIGH", "CRITICAL"}
    assert client.get("/api/agents/email/stats").get_json()["stats"]["total_emails"] == 0


def test_samples_cover_all_four_priorities(client):
    response = client.post("/api/agents/email/samples", json={"process": True})
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["imported_count"] >= 7
    assert payload["processed_count"] >= 7

    stats = client.get("/api/agents/email/stats").get_json()["stats"]
    assert stats["processed"] >= 7
    for level in ("critical", "high", "medium", "low"):
        assert stats[level] >= 1, f"no {level} email in the sample set"

    ranked = client.get("/api/agents/email/ranked").get_json()["emails"]
    urgency = [item for item in ranked if "URGENT" in item["subject"].upper()]
    assert urgency, "the misleading-urgency sample is missing"
    assert urgency[0]["priority"] == "LOW"
    assert "sufficient evidence" in urgency[0]["priority_explanation"]

    with_deadline = [item for item in ranked if item["deadlines"]]
    assert len(with_deadline) >= 5
    assert all(item["deadlines"][0]["text"] for item in with_deadline)


def test_dashboard_payload_has_the_fields_the_page_renders(client):
    client.post("/api/agents/email/samples", json={"process": True})
    ranked = client.get("/api/agents/email/ranked").get_json()["emails"]
    required = {
        "email_id",
        "rank",
        "subject",
        "sender",
        "summary",
        "priority",
        "priority_explanation",
        "deadlines",
        "required_action",
        "reply_required",
        "confidence",
        "key_points",
        "main_topic",
        "engine",
        "processing_status",
    }
    for item in ranked:
        assert required <= set(item)

    stats = client.get("/api/agents/email/stats").get_json()["stats"]
    assert {"total_emails", "critical", "high", "medium", "low", "by_priority"} <= set(stats)


def test_frontend_client_declares_the_email_endpoints():
    api_js = (REPO_ROOT / "frontend" / "src" / "js" / "api" / "api.js").read_text()
    for path in (
        "/agents/email/status",
        "/agents/email/stats",
        "/agents/email/emails",
        "/agents/email/ranked",
        "/agents/email/samples",
    ):
        assert path in api_js, f"{path} missing from the frontend API client"


def test_orchestrator_route_executes_the_email_agent(client):
    response = client.post(
        "/api/tasks",
        data=json.dumps({"agent_id": "agent_01", "input": {"action": "stats"}}),
        content_type="application/json",
    )
    assert response.status_code == 202
    body = response.get_json()
    assert body["status"] == "completed"
    assert body["output"]["result"] == "success"
    assert body["output"]["data"]["total_emails"] == 0
