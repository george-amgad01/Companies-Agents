"""Tests for the authoritative agent catalog and registry mapping."""

from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.catalog import get_catalog, get_entry, get_entry_by_directory
from app.orchestration.agent_registry import get_agent_registry


def test_catalog_has_six_stable_ids():
    catalog = get_catalog()
    assert len(catalog) == 6
    ids = [e["agent_id"] for e in catalog]
    for i in range(1, 7):
        assert f"agent_{i:02d}" in ids


def test_catalog_mapping_is_complete_and_unique():
    catalog = get_catalog()
    dirs = [e["directory"] for e in catalog]
    routes = [e["route"] for e in catalog]
    assert len(set(dirs)) == 6
    assert len(set(routes)) == 6
    expected = {
        "agent_01": ("Email", "email", "/agents/email"),
        "agent_02": ("Vacation Requests", "vacation_requests", "/agents/vacation_requests"),
        "agent_03": ("Customer Complaints", "customer_complaints", "/agents/customer_complaints"),
        "agent_04": ("CV & Role", "cv_role", "/agents/cv_role"),
        "agent_05": ("New Employee", "new_employee", "/agents/new_employee"),
        "agent_06": ("Meeting", "meeting", "/agents/meeting"),
    }
    for e in catalog:
        name, directory, route = expected[e["agent_id"]]
        assert e["name"] == name
        assert e["directory"] == directory
        assert e["route"] == route
        assert e["agent_type"] is None  # pending owner framework


def test_lookup_helpers():
    assert get_entry("agent_01")["directory"] == "email"
    assert get_entry_by_directory("meeting")["agent_id"] == "agent_06"
    assert get_entry("agent_99") is None


def test_registry_uses_catalog():
    registry = get_agent_registry()
    assert registry.agent_count() == 6
    email = registry.get_agent("agent_01")
    assert email["name"] == "Email"
    assert email["directory"] == "email"
    assert email["route"] == "/agents/email"
    assert email["implementation_status"] == "pending_configuration"