"""Collective integration tests for all discovered agents via the real platform.

Uses the canonical catalog, registry, LangGraph orchestrator and Flask API.
External side effects (LLM, SMTP) are faked; databases are temporary SQLite
files. Placeholder agents are verified as truthfully unavailable, never counted
as passing implementations.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app import create_app
from app.agents import load_agent_implementations
from app.agents.base.base_agent import BaseAgent
from app.agents.catalog import get_catalog
from app.orchestration import orchestrator as orchestrator_module
from app.orchestration.agent_registry import get_agent_registry
from app.orchestration.orchestrator import CentralOrchestrator

IMPLEMENTED = ("agent_01", "agent_02", "agent_03", "agent_04", "agent_06")
PLACEHOLDERS = ("agent_05",)

VALID_INPUTS = {
    "agent_01": {"action": "status"},
    "agent_02": {
        "action": "request",
        "leave_type": "annual",
        "start_date": "2030-01-07",
        "end_date": "2030-01-08",
        "conversation_id": "conv-integration",
    },
    "agent_03": {
        "action": "submit",
        "message": "My invoice is incorrect and I need a refund urgently.",
    },
    "agent_04": {
        "job_description": {
            "title": "Python Developer",
            "description": "Build and maintain REST APIs",
            "required_skills": ["Python", "Flask"],
        },
        "cvs": [
            {
                "cv_text": "Experienced Python and Flask developer with five years building REST APIs.",
                "candidate_label": "Jane",
            }
        ],
    },
    "agent_05": {},
    "agent_06": {"transcript": "Ahmed will prepare the report by Friday."},
}


def _context_for(agent_id):
    """Agent 02 requires a verified platform principal; others need none."""
    if agent_id != "agent_02":
        return None
    return {
        "actor_id": "emp-1",
        "actor": "emp-1",
        "roles": ["employee"],
        "employee_id": "emp-1",
        "principal_source": "test_dev_context",
    }


@pytest.fixture
def clean_orchestrator(monkeypatch):
    orchestrator_module._task_store.clear()
    orch = CentralOrchestrator()
    monkeypatch.setattr(orchestrator_module, "_orchestrator", orch)
    yield orch
    orchestrator_module._task_store.clear()


# -- Discovery / catalog / registry -----------------------------------------

def test_catalog_registry_and_classes_are_consistent():
    catalog = get_catalog()
    assert len(catalog) == 6
    registry = get_agent_registry()
    load_agent_implementations()
    registered = BaseAgent.list_registered()

    for slot in catalog:
        agent_id = slot["agent_id"]
        assert registry.is_registered(agent_id)
        assert registry.get_agent(agent_id)["name"] == slot["name"]
        assert agent_id in registered
        assert registered[agent_id].agent_id == agent_id


def test_loader_repairs_missing_agent_registration():
    """A cached import must not leave an implemented agent unregistered."""
    from app.agents.base.base_agent import _REGISTERED_AGENTS

    saved = _REGISTERED_AGENTS.pop("agent_04")
    try:
        assert BaseAgent.get_registered("agent_04") is None
        load_agent_implementations()
        assert BaseAgent.get_registered("agent_04") is not None
    finally:
        _REGISTERED_AGENTS["agent_04"] = saved


def test_implemented_agents_are_ready_and_placeholders_are_not():
    registry = get_agent_registry()
    for agent_id in IMPLEMENTED:
        assert registry.get_agent(agent_id)["implementation_status"] == "ready"
    for agent_id in PLACEHOLDERS:
        assert (
            registry.get_agent(agent_id)["implementation_status"]
            == "pending_configuration"
        )


# -- Orchestrator per-agent execution ---------------------------------------

@pytest.mark.parametrize("agent_id", IMPLEMENTED)
def test_implemented_agent_through_orchestrator(clean_orchestrator, agent_id):
    result = clean_orchestrator.submit_task(
        agent_id=agent_id, input=VALID_INPUTS[agent_id], context=_context_for(agent_id)
    )
    assert result["task_id"].startswith("task_")
    assert result["agent_id"] == agent_id
    # agent_06 cannot analyse without Kilo credentials, so it must report
    # pending_configuration truthfully, not a fabricated success.
    if agent_id == "agent_06":
        assert result["status"] == "pending_configuration"
        assert result["output"]["implemented"] is False
    else:
        assert result["status"] == "completed"
        assert result["error"] is None
        assert isinstance(result["output"], dict)

    stored = clean_orchestrator.get_task(result["task_id"])
    assert stored is not None
    assert stored["task_id"] == result["task_id"]


@pytest.mark.parametrize("agent_id", PLACEHOLDERS)
def test_placeholder_agents_report_truthfully(clean_orchestrator, agent_id):
    result = clean_orchestrator.submit_task(
        agent_id=agent_id, input=VALID_INPUTS[agent_id]
    )
    assert result["status"] == "pending_configuration"
    assert result["output"]["result"] == "pending_configuration"
    assert result["output"]["implemented"] is False


@pytest.mark.parametrize("agent_id", IMPLEMENTED)
def test_bad_input_does_not_corrupt_next_task(clean_orchestrator, agent_id):
    bad = clean_orchestrator.submit_task(
        agent_id=agent_id,
        input={"action": "definitely_not_supported"},
        context=_context_for(agent_id),
    )
    assert bad["status"] == "failed"

    good = clean_orchestrator.submit_task(
        agent_id=agent_id, input=VALID_INPUTS[agent_id], context=_context_for(agent_id)
    )
    expected = "pending_configuration" if agent_id == "agent_06" else "completed"
    assert good["status"] == expected
    assert good["error"] is None
    assert good["task_id"] != bad["task_id"]


def test_sequential_tasks_have_isolated_state(clean_orchestrator):
    ids = []
    for agent_id in IMPLEMENTED:
        result = clean_orchestrator.submit_task(
            agent_id=agent_id, input=VALID_INPUTS[agent_id], context=_context_for(agent_id)
        )
        ids.append(result["task_id"])
    assert len(ids) == len(set(ids))
    for task_id in ids:
        task = clean_orchestrator.get_task(task_id)
        assert task["task_id"] == task_id


# -- Meeting Agent end-to-end with isolated services ------------------------

def test_meeting_success_creates_persisted_employee_tasks(
    clean_orchestrator, monkeypatch, tmp_path
):
    import app.repositories.meeting_repository as meeting_repo_module

    analysis = {
        "summary": "The team agreed to launch next week.",
        "decisions": [
            {
                "description": "Launch next week.",
                "evidence": "We agreed to launch next week.",
            }
        ],
        "action_items": [
            {
                "title": "Prepare the launch report.",
                "employee_name": "Ahmed",
                "deadline": "Friday",
                "confidence": "high",
                "evidence": "Ahmed will prepare the report by Friday.",
            }
        ],
    }

    class FakeKilo:
        def is_configured(self):
            return True

        def chat(self, **kwargs):
            return {
                "status": "success",
                "content": json.dumps(analysis),
                "model": "audit-fake-model",
            }

    db_path = (tmp_path / "audit_meeting.db").as_posix()
    monkeypatch.setenv("MEETING_AGENT_DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setattr(meeting_repo_module, "_repository", None)
    repo = meeting_repo_module.get_meeting_repository()
    repo.init_schema()
    monkeypatch.setattr(meeting_repo_module, "_repository", repo)

    monkeypatch.setattr(
        "app.agents.agent_06.agent.get_kilo_client", lambda: FakeKilo()
    )
    emails = []
    monkeypatch.setattr(
        orchestrator_module,
        "send_task_email",
        lambda **kwargs: emails.append(kwargs)
        or {"success": True, "message": "fake email sent"},
    )

    result = clean_orchestrator.submit_task(
        agent_id="agent_06",
        input={
            "transcript": "We agreed to launch next week. Ahmed will prepare the report by Friday.",
            "employee_emails": {"Ahmed": "ahmed@example.com"},
            "meeting_date": "2026-12-17",
        },
    )
    assert result["status"] == "completed"
    assert result["output"]["result"] == "success"
    assert result["output"]["meeting_saved"] is True
    assert len(result["action_tasks"]) == 1
    assert len(emails) == 1

    action_task = clean_orchestrator.get_task(result["action_tasks"][0])
    assert action_task["employee_name"] == "Ahmed"
    assert action_task["employee_status"] == "Unread"
    assert action_task["notification_status"] == "sent"
    assert action_task["normalized_deadline"] is not None

    updated = clean_orchestrator.update_task_status(
        result["action_tasks"][0], "Read", "Seen"
    )
    assert updated["employee_status"] == "Read"
    stored = repo.get_employee_task(result["action_tasks"][0])
    assert stored["employee_status"] == "Read"

    stats = clean_orchestrator.get_employee_task_statistics()
    assert stats["total_tasks"] == 1
    assert stats["read_tasks"] == 1


# -- API integration ---------------------------------------------------------

@pytest.fixture
def client(monkeypatch):
    app = create_app()
    return app.test_client()


def test_api_lists_and_resolves_every_agent(client):
    resp = client.get("/api/agents")
    assert resp.status_code == 200
    agents = resp.get_json()["agents"]
    assert len(agents) == 6
    for agent_id in IMPLEMENTED + PLACEHOLDERS:
        detail = client.get(f"/api/agents/{agent_id}")
        assert detail.status_code == 200
        assert detail.get_json()["agent"]["agent_id"] == agent_id
    assert client.get("/api/agents/agent_99").status_code == 404


def test_api_submits_and_retrieves_tasks_for_all_agents(client):
    created = []
    for agent_id, payload in VALID_INPUTS.items():
        headers = (
            {"X-Dev-Actor": "emp-1", "X-Dev-Roles": "employee", "X-Dev-Employee": "emp-1"}
            if agent_id == "agent_02"
            else {}
        )
        resp = client.post(
            "/api/tasks",
            data=json.dumps({"agent_id": agent_id, "input": payload}),
            content_type="application/json",
            headers=headers,
        )
        assert resp.status_code == 202
        body = resp.get_json()
        assert body["agent_id"] == agent_id
        assert isinstance(body["action_tasks"], list)
        created.append((agent_id, body["task_id"]))

    for agent_id, task_id in created:
        detail = client.get(f"/api/tasks/{task_id}")
        assert detail.status_code == 200
        assert detail.get_json()["task"]["task_id"] == task_id

    listing = client.get("/api/tasks")
    assert listing.status_code == 200
    assert listing.get_json()["count"] >= len(created)


def test_api_meeting_management_endpoints(client):
    assert client.get("/api/tasks/employee").status_code == 200
    stats = client.get("/api/tasks/statistics")
    assert stats.status_code == 200
    assert "total_tasks" in stats.get_json()["statistics"]
    run = client.post("/api/tasks/reminders/run")
    assert run.status_code == 200
    assert "reminders" in run.get_json()

    invalid = client.patch(
        "/api/tasks/unknown/status",
        data=json.dumps({"status": "NotAStatus"}),
        content_type="application/json",
    )
    assert invalid.status_code == 400


def test_unknown_agent_error_is_truthful(client):
    resp = client.post(
        "/api/tasks",
        data=json.dumps({"agent_id": "agent_99", "input": {}}),
        content_type="application/json",
    )
    assert resp.status_code == 404
    assert resp.get_json()["success"] is False
