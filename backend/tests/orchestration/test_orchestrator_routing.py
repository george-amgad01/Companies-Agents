"""Orchestration tests for LangGraph graph and agent routing."""

from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.orchestration.graph_builder import build_graph
from app.orchestration.agent_registry import get_agent_registry


def test_graph_builds():
    graph = build_graph()
    assert graph is not None


def test_registry_has_six_agents():
    registry = get_agent_registry()
    assert registry.agent_count() == 6
    ids = registry.get_agent_ids()
    for i in range(1, 7):
        assert f"agent_{i:02d}" in ids


def test_all_agents_are_registered():
    registry = get_agent_registry()
    for i in range(1, 7):
        assert registry.is_registered(f"agent_{i:02d}") is True


def test_graph_routes_unimplemented_agents_to_the_placeholder():
    graph = build_graph()
    # agent_01 (Email), agent_03, agent_04 and agent_06 (Meeting) now have
    # implementations. Only agent_02 and agent_05 remain unimplemented.
    for i in (2, 5):
        agent_id = f"agent_{i:02d}"
        result = graph.invoke(
            {
                "task_id": f"test_{agent_id}",
                "agent_id": agent_id,
                "input": {},
                "status": "submitted",
                "error": None,
                "history": [],
                "current_step": "submitted",
                "permission_checked": False,
                "registration_checked": False,
            }
        )
        if agent_id == "agent_04":
            assert result["status"] != "pending_configuration"
            assert result["output"]["result"] != "pending_configuration"
        elif agent_id == "agent_03":
            assert result["status"] != "pending_configuration"
            assert result["output"]["result"] != "pending_configuration"
        else:
            assert result["status"] == "pending_configuration"
            assert result["output"]["result"] == "pending_configuration"
            assert result["output"]["implemented"] is False


def test_graph_rejects_unknown_agent():
    graph = build_graph()
    result = graph.invoke(
        {
            "task_id": "test_unknown",
            "agent_id": "agent_99",
            "input": {},
            "status": "submitted",
            "error": None,
            "history": [],
            "current_step": "submitted",
            "permission_checked": False,
            "registration_checked": False,
        }
    )
    assert result["status"] == "failed"


def test_graph_executes_the_email_agent():
    graph = build_graph()
    result = graph.invoke(
        {
            "task_id": "test_agent_01",
            "agent_id": "agent_01",
            "input": {"action": "status"},
            "status": "submitted",
            "error": None,
            "history": [],
            "current_step": "submitted",
            "permission_checked": False,
            "registration_checked": False,
        }
    )
    assert result["status"] == "completed"
    assert result["output"]["result"] == "success"
    assert result["output"]["data"]["agent_id"] == "agent_01"


def test_graph_executes_the_meeting_agent():
    """Agent 06 is implemented and must never fabricate a successful analysis."""
    registry = get_agent_registry()
    assert registry.get_agent("agent_06")["implementation_status"] == "ready"

    graph = build_graph()
    result = graph.invoke(
        {
            "task_id": "test_agent_06",
            "agent_id": "agent_06",
            "input": {},
            "status": "submitted",
            "error": None,
            "history": [],
            "current_step": "submitted",
            "permission_checked": False,
            "registration_checked": False,
        }
    )
    assert result["output"]["result"] in {"error", "not_configured"}
    assert result["output"].get("implemented") is not True
