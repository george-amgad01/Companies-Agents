"""Shared LangGraph agent state."""

from __future__ import annotations

from typing import Any, Optional
from typing_extensions import TypedDict


class AgentState(TypedDict, total=False):
    """Shared state carried through the LangGraph workflow.

    All fields are optional to allow progressive population as the
    workflow advances through its nodes.
    """

    task_id: str
    agent_id: Optional[str]
    input: dict[str, Any]
    output: Optional[dict[str, Any]]
    status: str
    error: Optional[str]
    metadata: Optional[dict[str, Any]]
    history: list[dict[str, Any]]
    current_step: Optional[str]
    permission_checked: bool
    registration_checked: bool
