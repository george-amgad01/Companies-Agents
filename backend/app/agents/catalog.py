"""Authoritative agent catalog.

This module is the SINGLE source of truth mapping an internal agent ID to its
business name, documentation directory, frontend display name, route, agent
type and status. Every component (registry, API, frontend) must consume this
mapping instead of defining its own.

Internal IDs (``agent_01`` … ``agent_06``) are stable and must not change.
Directory names are documentation/organization names only and are NOT used as
Python module names for the executable code (which stays in
``app/agents/agent_0N`` to avoid import ambiguity, e.g. the stdlib ``email``).
"""

from __future__ import annotations

from typing import Any, Optional

# Agent type is ``None`` until the project owner supplies the agent-type
# framework (master prompt section 13). Do not invent classifications.
AGENT_CATALOG: list[dict[str, Any]] = [
    {
        "slot_number": 1,
        "agent_id": "agent_01",
        "name": "Email",
        "directory": "email",
        "display_name": "Email",
        "route": "/agents/email",
        "agent_type": None,
        "description": (
            "Summarises incoming email and ranks it by priority "
            "(CRITICAL/HIGH/MEDIUM/LOW) with an explanation and confidence score."
        ),
        "capabilities": [
            "email.summarize",
            "email.classify_priority",
            "email.rank",
            "email.extract_deadlines",
            "email.import",
            "email.store",
        ],
        "status": "ready",
        "implementation_status": "ready",
        "registration_status": "registered",
        "input_schema": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": [
                        "status",
                        "stats",
                        "list_ranked",
                        "get_email",
                        "import_emails",
                        "process_email",
                        "reprocess_email",
                        "process_pending",
                        "analyze_email",
                        "load_samples",
                    ],
                },
                "email": {"type": "object"},
                "emails": {"type": "array", "items": {"type": "object"}},
                "email_id": {"type": "string"},
                "priority": {"type": "string", "enum": ["CRITICAL", "HIGH", "MEDIUM", "LOW"]},
                "limit": {"type": "integer"},
                "force": {"type": "boolean"},
                "process": {"type": "boolean"},
            },
        },
        "output_schema": {
            "type": "object",
            "properties": {
                "agent_id": {"type": "string"},
                "result": {"type": "string"},
                "action": {"type": "string"},
                "data": {"type": "object"},
            },
        },
        "permission_requirements": ["email:read", "email:analyze", "email:store"],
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
        "description": (
            "Autonomous AI Leave Management Agent: understands leave requests, "
            "validates effective policies, uses an authoritative ledger, evaluates "
            "coverage, resolves eligible conflicts within configured limits, and "
            "executes only validated and authorized operations."
        ),
        "capabilities": [
            "leave.request.understand",
            "leave.policy.validate",
            "leave.duration.calculate",
            "leave.balance.ledger",
            "leave.coverage.check",
            "leave.conflict.resolve",
            "leave.decision.execute",
            "leave.cancellation",
            "leave.appeal",
            "leave.human_review",
            "leave.audit",
            "leave.notification",
        ],
        "status": "ready",
        "implementation_status": "ready",
        "registration_status": "registered",
        "input_schema": {"type": "object", "properties": {"action": {"type": "string"}, "message": {"type": "string"}, "leave_type": {"type": "string"}, "start_date": {"type": "string"}, "end_date": {"type": "string"}}},
        "output_schema": {"type": "object", "properties": {"result": {"type": "string"}, "decision_level": {"type": "string"}, "request_id": {"type": "string"}}},
        "permission_requirements": ["leave:request:submit", "leave:decision:execute"],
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
        "description": "Customer Complaints specialist agent for deterministic complaint classification, priority detection, department routing, status lifecycle tracking, and human-gated escalation recommendations.",
        "capabilities": [
            "complaint_classification",
            "priority_detection",
            "department_routing",
            "status_lifecycle",
            "escalation_recommendation",
        ],
        "status": "registered",
        "implementation_status": "ready",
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
        "description": "Screens 1 to 10 CVs against a customizable job description and scoring_config, returning explainable scores and ranked recommendations.",
        "capabilities": [
            "cv_text_extraction",
            "skills_matching",
            "experience_estimation",
            "explainable_scoring",
            "candidate_ranking",
        ],
        "status": "registered",
        "implementation_status": "ready",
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
            "Meeting Intelligence Agent: analyzes transcripts, extracts "
            "decisions and action items, and enables employee task creation, "
            "notification, reminders and status tracking."
        ),
        "capabilities": [
            "meeting_summarization",
            "decision_extraction",
            "action_item_extraction",
            "employee_task_creation",
            "email_notifications",
            "task_reminders",
            "task_status_tracking",
            "employee_comments",
            "admin_task_statistics",
        ],
        "status": "registered",
        "implementation_status": "ready",
        "registration_status": "registered",
        "input_schema": {
            "required": ["transcript"],
            "properties": {
                "transcript": {"type": "string"},
                "employee_emails": {"type": "object"},
                "meeting_date": {"type": "string"},
            },
        },
        "output_schema": {
            "required": ["summary", "decisions", "action_items"]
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