"""Tool declarations for Agent 02.

Tools are deterministic services owned by the agent; the model has no tool
calling access. Permissions are metadata; the real guard lives in
``app.core.permissions``.
"""

from __future__ import annotations

from typing import Any

TOOLS: list[dict[str, Any]] = [
    {
        "name": "leave.policy.validate",
        "purpose": "Validate a request against an approved, effective policy version.",
        "permission": "leave:request:submit",
        "llm_callable": False,
    },
    {
        "name": "leave.calendar.duration",
        "purpose": "Calculate working days using the effective work calendar.",
        "permission": "leave:request:submit",
        "llm_callable": False,
    },
    {
        "name": "leave.ledger.balance",
        "purpose": "Read the authoritative balance derived from the append-only ledger.",
        "permission": "leave:balance:read:self",
        "llm_callable": False,
    },
    {
        "name": "leave.coverage.check",
        "purpose": "Check team capacity and approved reservations.",
        "permission": "leave:team:read",
        "llm_callable": False,
    },
    {
        "name": "leave.conflict.resolve",
        "purpose": "Enumerate feasible allocations and validate a bounded LLM selection.",
        "permission": "leave:decision:execute",
        "llm_callable": False,
    },
    {
        "name": "leave.execution.approve",
        "purpose": "Transactionally reserve leave, persist decision, audit and outbox.",
        "permission": "leave:decision:execute",
        "llm_callable": False,
    },
    {
        "name": "leave.execution.cancel",
        "purpose": "Cancel with an independent lifecycle and release only unused days.",
        "permission": "leave:request:cancel:self",
        "llm_callable": False,
    },
    {
        "name": "leave.appeal",
        "purpose": "Submit or decide an appeal without erasing the original decision.",
        "permission": "leave:appeal:submit",
        "llm_callable": False,
    },
]


def list_tools() -> list[dict[str, Any]]:
    return [dict(tool) for tool in TOOLS]
