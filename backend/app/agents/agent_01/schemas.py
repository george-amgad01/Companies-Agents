"""Input/output schemas for the Email Agent (agent_01).

Every model is validated with Pydantic so a malformed email, an invalid
priority or a bad LLM response is rejected instead of stored.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

PriorityLevel = Literal["CRITICAL", "HIGH", "MEDIUM", "LOW"]
PRIORITY_LEVELS: tuple[str, ...] = ("CRITICAL", "HIGH", "MEDIUM", "LOW")
PRIORITY_ORDER: dict[str, int] = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
ActionKind = Literal["deliverable", "rsvp", "informational"]


class DeadlineInfo(BaseModel):
    """A date or time window extracted from an email."""

    text: str = Field(description="The phrase that produced this deadline")
    kind: str = Field(default="explicit_date", description="How the date was recognised")
    resolved_at: Optional[datetime] = Field(default=None, description="Resolved UTC timestamp")
    days_remaining: Optional[float] = Field(
        default=None, description="Days from the reference time; negative when overdue"
    )


class PrioritySignal(BaseModel):
    """One weighted reason behind a priority decision."""

    signal: str
    weight: float
    evidence: str = ""


class PriorityAssessment(BaseModel):
    """Priority level plus the evidence that produced it."""

    level: PriorityLevel
    score: float = 0.0
    confidence: float = 0.5
    explanation: str = ""
    signals: list[PrioritySignal] = Field(default_factory=list)


class EmailInput(BaseModel):
    """An email to import or analyse."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="allow")

    message_id: Optional[str] = None
    thread_id: Optional[str] = None
    sender: str = Field(min_length=1, description="Sender address or handle")
    sender_name: Optional[str] = None
    recipient: Optional[str] = None
    subject: str = ""
    body: str = ""
    received_at: Optional[datetime] = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("received_at")
    @classmethod
    def _aware(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def _require_content(self) -> "EmailInput":
        if not (self.subject or "").strip() and not (self.body or "").strip():
            raise ValueError("Email content is missing: provide a subject or a body")
        return self


class EmailAnalysis(BaseModel):
    """Everything the agent derives from one email."""

    summary: str
    main_topic: str = "General correspondence"
    key_points: list[str] = Field(default_factory=list)
    deadlines: list[DeadlineInfo] = Field(default_factory=list)
    required_action: Optional[str] = None
    action_kind: ActionKind = "informational"
    reply_required: bool = False
    priority: PriorityAssessment
    language: str = "en"
    engine: Literal["kilo_gateway", "heuristic"] = "heuristic"
    llm_status: str = "not_configured"
    content_missing: bool = False

    def to_record_fields(self) -> dict[str, Any]:
        """Flatten the analysis into the columns of ``EmailRecord``."""
        next_deadline = next(
            (d for d in self.deadlines if d.resolved_at is not None), None
        )
        return {
            "summary": self.summary,
            "main_topic": self.main_topic,
            "key_points": list(self.key_points),
            "deadlines": [
                {
                    "text": d.text,
                    "kind": d.kind,
                    "resolved_at": d.resolved_at.isoformat() if d.resolved_at else None,
                    "days_remaining": d.days_remaining,
                }
                for d in self.deadlines
            ],
            "next_deadline_at": next_deadline.resolved_at if next_deadline else None,
            "next_deadline_days": next_deadline.days_remaining if next_deadline else None,
            "required_action": self.required_action,
            "reply_required": self.reply_required,
            "priority": self.priority.level,
            "priority_score": self.priority.score,
            "priority_explanation": self.priority.explanation,
            "priority_signals": [s.model_dump() for s in self.priority.signals],
            "confidence": self.priority.confidence,
            "language": self.language,
            "engine": self.engine,
            "llm_status": self.llm_status,
            "content_missing": self.content_missing,
            "processing_status": "processed",
            "processing_error": None,
        }


class LLMDeadline(BaseModel):
    text: str
    date: Optional[str] = None


class LLMEmailAnalysis(BaseModel):
    """Structured output required from Kilo Gateway.

    Validated before use; anything that does not fit is discarded rather than
    turned into a plausible-looking summary.
    """

    model_config = ConfigDict(extra="ignore")

    summary: str = Field(min_length=1)
    main_topic: str = "General correspondence"
    key_points: list[str] = Field(default_factory=list)
    deadlines: list[LLMDeadline] = Field(default_factory=list)
    required_action: Optional[str] = None
    reply_required: bool = False
    priority_level: PriorityLevel
    priority_reason: str = ""
    confidence: Optional[float] = None
    language: Optional[str] = None


class ImportResult(BaseModel):
    imported: list[str] = Field(default_factory=list)
    duplicates: list[str] = Field(default_factory=list)
    rejected: list[dict[str, Any]] = Field(default_factory=list)
