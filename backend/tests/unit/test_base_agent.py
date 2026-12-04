"""Unit tests for the BaseAgent contract."""

from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.base.base_agent import BaseAgent, PlaceholderAgent


def test_base_agent_metadata():
    agent = PlaceholderAgent()
    meta = agent.metadata()
    assert meta["agent_id"] == "placeholder"
    assert meta["implementation_status"] == "pending_configuration"
    status = agent.status_report()
    assert status["available"] is False


def test_placeholder_execute_returns_pending():
    agent = PlaceholderAgent()
    result = agent.execute({"key": "value"})
    assert result["result"] == "pending_configuration"
    assert result["implemented"] is False


def test_placeholder_validate_input():
    agent = PlaceholderAgent()
    assert agent.validate_input({}) is True
    assert agent.validate_input({"a": 1}) is True
    assert agent.validate_input("not a dict") is False
