"""Authoritative agent catalog.

This module is the SINGLE source of truth mapping an internal agent ID to its
business name, documentation directory, frontend display name, route, agent
type and status. Every component (registry, API, frontend) must consume this
mapping instead of defining its own.

Internal IDs (agent_01 ... agent_06) are stable and must not change.
Directory names are documentation/organization names only.
"""

from __future__ import annotations

from typing import Any, Optional

AGENT_CATALOG: list[dict[str, Any]] = [
    {
        "slot_number": 1,
        "agent_id": "agent_01",
        "name": "Email",
        "directory": "email",
        "display_name": "Email",
        "route": "/agents/email",
        "agent_type": None,
        "description": "Email specialist agent. Business responsibilities pending project owner specification.",
        "capabilities": [],
        "status": "registered",
        "implementation_status": "pending_configuration",
        "registration_status": "registered",
        "input_schema": {},
        "output_schema": {},
        "permission_requirements": [],
        "execution_interface": "orchestrator_dispatch",
    },
    {
        "slot_number": 2,
        "agent_id": "agent_02",
        "name": "Vacation Requests",
        "directory": "vacation_requests",
        "display_name": "Vacation Requests",
        "route": "/agents/vacation_requests",
        "agent_type": None,
        "description": "Vacation Requests specialist agent. Business responsibilities pending project owner specification.",
        "capabilities": [],
        "status": "registered",
        "implementation_status": "pending_configuration",
        "registration_status": "registered",
        "input_schema": {},
        "output_schema": {},
        "permission_requirements": [],
        "execution_interface": "orchestrator_dispatch",
    },
    {
        "slot_number": 3,
        "agent_id": "agent_03",
        "name": "Customer Complaints",
        "directory": "customer_complaints",
        "display_name": "Customer Complaints",
        "route": "/agents/customer_complaints",
        "agent_type": None,
        "description": "Customer Complaints specialist agent. Business responsibilities pending project owner specification.",
        "capabilities": [],
        "status": "registered",
        "implementation_status": "pending_configuration",
        "registration_status": "registered",
        "input_schema": {},
        "output_schema": {},
        "permission_requirements": [],
        "execution_interface": "orchestrator_dispatch",
    },
    {
        "slot_number": 4,
        "agent_id": "agent_04",
        "name": "CV & Role",
        "directory": "cv_role",
        "display_name": "CV & Role",
        "route": "/agents/cv_role",
        "agent_type": None,
        "description": "CV & Role specialist agent. Business responsibilities pending project owner specification.",
        "capabilities": [],
        "status": "registered",
        "implementation_status": "pending_configuration",
        "registration_status": "registered",
        "input_schema": {},
        "output_schema": {},
        "permission_requirements": [],
        "execution_interface": "orchestrator_dispatch",
    },
    {
        "slot_number": 5,
        "agent_id": "agent_05",
        "name": "New Employee",
        "directory": "new_employee",
        "display_name": "New Employee",
        "route": "/agents/new_employee",
        "agent_type": None,
        "description": "New Employee specialist agent. Business responsibilities pending project owner specification.",
        "capabilities": [],
        "status": "registered",
        "implementation_status": "pending_configuration",
        "registration_status": "registered",
        "input_schema": {},
        "output_schema": {},
        "permission_requirements": [],
        "execution_interface": "orchestrator_dispatch",
    },
    {
        "slot_number": 6,
        "agent_id": "agent_06",
        "name": "Meeting",
        "directory": "meeting",
        "display_name": "Meeting",
        "route": "/agents/meeting",
        "agent_type": None,
        "description": (
            "Meeting Intelligence Agent responsible for analyzing "
            "meeting transcripts, extracting decisions and action items, "
            "creating employee tasks, sending notifications, and tracking "
            "task progress."
        ),
        "capabilities": [
            "Meeting transcript analysis",
            "Decision extraction",
            "Action item extraction",
            "Employee task creation",
            "Email notifications",
            "Task status tracking",
            "Employee comments",
            "Admin task statistics",
        ],
        "status": "registered",
        "implementation_status": "pending_configuration",
        "registration_status": "registered",
        "input_schema": {
            "required": ["transcript"],
            "properties": {
                "transcript": {"type": "string"},
                "employee_emails": {"type": "object"},
            },
        },
        "output_schema": {
            "required": ["summary", "decisions", "action_items"],
        },
        "permission_requirements": [],
        "execution_interface": "orchestrator_dispatch",
    },
]


def get_catalog() -> list[dict[str, Any]]:
    """Return a deep-ish copy of the catalog (one dict per slot)."""
    return [dict(entry) for entry in AGENT_CATALOG]


def get_entry(agent_id: str) -> Optional[dict[str, Any]]:
    for entry in AGENT_CATALOG:
        if entry["agent_id"] == agent_id:
            return dict(entry)
    return None


def get_entry_by_directory(directory: str) -> Optional[dict[str, Any]]:
    for entry in AGENT_CATALOG:
        if entry["directory"] == directory:
            return dict(entry)
    return None