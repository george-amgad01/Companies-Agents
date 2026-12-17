"""Tool definitions exposed by the Email Agent.

The agent is called through the orchestrator, so these tools describe the
actions it accepts rather than external services. Each entry states the input
schema and the permission it needs so the platform's permission hook can gate
it once enforcement is enabled.
"""

from __future__ import annotations

from typing import Any, Dict, List

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "email.import",
        "purpose": "Store one or more emails, skipping duplicates by stable identifier.",
        "input_schema": {"emails": "array<email>"},
        "output_schema": {"imported": "array<email_id>", "duplicates": "array<email_id>"},
        "permission": "email:store",
        "failure_conditions": ["invalid email payload", "database unavailable"],
    },
    {
        "name": "email.summarize",
        "purpose": "Summarise an email: subject, sender, summary, key points, deadlines.",
        "input_schema": {"email_id": "string"},
        "output_schema": {"summary": "string", "key_points": "array<string>"},
        "permission": "email:analyze",
        "failure_conditions": ["unknown email id", "empty email content"],
    },
    {
        "name": "email.classify_priority",
        "purpose": "Assign CRITICAL/HIGH/MEDIUM/LOW with an explanation and confidence.",
        "input_schema": {"email_id": "string"},
        "output_schema": {"priority": "string", "explanation": "string", "confidence": "number"},
        "permission": "email:analyze",
        "failure_conditions": ["analysis engine unavailable"],
    },
    {
        "name": "email.rank",
        "purpose": "Rank processed emails by priority, then nearest deadline, then recency.",
        "input_schema": {"priority": "string?", "limit": "integer?"},
        "output_schema": {"emails": "array<email>"},
        "permission": "email:read",
        "failure_conditions": ["database unavailable"],
    },
    {
        "name": "email.stats",
        "purpose": "Return totals and per-priority counts for the dashboard.",
        "input_schema": {},
        "output_schema": {"total_emails": "integer", "by_priority": "object"},
        "permission": "email:read",
        "failure_conditions": ["database unavailable"],
    },
]


def list_tools() -> List[Dict[str, Any]]:
    return list(TOOLS)
