"""Integration tests for Flask API endpoints."""

from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import json

from app import create_app


def test_health_endpoint():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["status"] == "healthy"
    assert data["orchestrator"] == "operational"
    assert data["agents_registered"] == 6


def test_root_endpoint():
    app = create_app()
    client = app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["version"] == "1.0.0-foundation"


def test_list_agents_returns_six():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/agents")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["count"] == 6
    agent_ids = [a["agent_id"] for a in data["agents"]]
    for i in range(1, 7):
        assert f"agent_{i:02d}" in agent_ids


def test_get_agent_detail():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/agents/agent_01")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["agent"]["agent_id"] == "agent_01"
    # agent_01 (Email) is implemented; the other five slots are still pending.
    assert data["agent"]["implementation_status"] == "ready"


def test_get_agent_not_found():
    app = create_app()
    client = app.test_client()
    resp = client.get("/api/agents/agent_99")
    assert resp.status_code == 404


def test_submit_task_to_leave_agent():
    app = create_app()
    client = app.test_client()
    resp = client.post(
        "/api/tasks",
        data=json.dumps({"agent_id": "agent_02", "input": {"foo": "bar"}}),
        content_type="application/json",
        headers={"X-Dev-Actor": "emp-1", "X-Dev-Roles": "employee", "X-Dev-Employee": "emp-1"},
    )
    assert resp.status_code == 202
    data = resp.get_json()
    assert data["success"] is True
    assert data["task_id"] is not None
    assert data["agent_id"] == "agent_02"
    assert data["status"] == "completed"
    assert data["output"]["result"] == "needs_information"
    assert data["output"]["implemented"] is True


def test_submit_task_unknown_agent():
    app = create_app()
    client = app.test_client()
    resp = client.post(
        "/api/tasks",
        data=json.dumps({"agent_id": "agent_99", "input": {}}),
        content_type="application/json",
    )
    assert resp.status_code == 404


def test_get_task_and_history():
    app = create_app()
    client = app.test_client()
    submit = client.post(
        "/api/tasks",
        data=json.dumps({"agent_id": "agent_03", "input": {}}),
        content_type="application/json",
    )
    task_id = submit.get_json()["task_id"]

    resp = client.get(f"/api/tasks/{task_id}")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    assert data["task"]["task_id"] == task_id

    hist = client.get("/api/tasks")
    assert hist.status_code == 200
    hist_data = hist.get_json()
    assert hist_data["success"] is True
    assert hist_data["count"] >= 1
