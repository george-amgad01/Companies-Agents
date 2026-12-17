"""Pydantic schemas for the Meeting Intelligence Agent (agent_06)."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class MeetingInput(BaseModel):
    """Input received by the Meeting Agent."""

    transcript: str = Field(
        ..., min_length=1, description="The original meeting transcript."
    )
    employee_emails: Optional[dict[str, str]] = Field(
        default=None,
        description="Mapping of employee names to email addresses.",
    )


class Decision(BaseModel):
    """A decision explicitly stated during a meeting."""

    description: str = Field(..., min_length=1)
    evidence: str = Field(
        ...,
        min_length=1,
        description="Original transcript sentence supporting the decision.",
    )


class ActionItem(BaseModel):
    """A task extracted from the meeting."""

    title: str = Field(..., min_length=1)
    employee_name: Optional[str] = Field(
        default=None, description="Assigned employee name, or null if unclear."
    )
    deadline: Optional[str] = Field(
        default=None, description="Deadline as stated in the transcript."
    )
    confidence: Literal["high", "medium", "low"]
    evidence: str = Field(
        ...,
        min_length=1,
        description="Original transcript evidence supporting this task.",
    )


class MeetingAnalysisOutput(BaseModel):
    """Structured output produced by meeting analysis."""

    summary: str
    decisions: list[Decision]
    action_items: list[ActionItem]
