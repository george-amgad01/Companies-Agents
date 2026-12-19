"""Regression tests for agent implementation loading."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents import load_agent_implementations
from app.agents.base.base_agent import BaseAgent
from app.orchestration.agent_registry import get_agent_registry


def test_loading_is_idempotent_for_registered_classes():
    """Repeated load must not replace registered class objects.

    Reloading an already-imported module creates a new class object and makes
    object identity (and therefore orchestrator dispatch) depend on import or
    test order. See BUG-01 in the audit report.
    """
    load_agent_implementations()
    before = BaseAgent.list_registered()
    load_agent_implementations()
    after = BaseAgent.list_registered()
    assert before == after  # same keys mapped to the exact same class objects
    for agent_id, cls in before.items():
        assert after[agent_id] is cls


def test_all_six_slots_still_resolve_after_repeated_loading():
    load_agent_implementations()
    load_agent_implementations()
    registry = get_agent_registry()
    for agent_id in registry.get_agent_ids():
        assert BaseAgent.get_registered(agent_id) is not None
        assert BaseAgent.get_registered(agent_id).agent_id == agent_id
