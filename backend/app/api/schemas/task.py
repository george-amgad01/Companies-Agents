"""Task schemas."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class TaskSubmitRequest(BaseModel):
    """Schema for submitting a task to an agent."""

    agent_id: str = Field(
        description="Target agent ID"
    )

    input: dict[str, Any] = Field(
        default_factory=dict,
        description="Task input payload"
    )

    metadata: Optional[dict[str, Any]] = Field(
        default=None,
        description="Additional task metadata"
    )


class TaskResponse(BaseModel):
    """Schema for the task submission response."""

    task_id: str
    agent_id: str
    status: str

    output: Optional[dict[str, Any]] = None
    error: Optional[str] = None

    action_tasks: list[str] = Field(
        default_factory=list,
        description="IDs of individual employee action tasks"
    )