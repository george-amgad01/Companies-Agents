"""Agent 03 (Customer Complaints) input, output, and configuration schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

MAX_SUBJECT_LENGTH = 300
MAX_MESSAGE_LENGTH = 10_000
MAX_NOTE_LENGTH = 1_000
MAX_CONTACT_LENGTH = 200
MAX_ATTACHMENTS = 20

ComplaintAction = Literal["submit", "transition_status", "record_approval"]
ComplaintPriority = Literal["low", "medium", "high", "urgent"]
ComplaintStatus = Literal[
    "new",
    "classified",
    "assigned",
    "escalated",
    "pending_approval",
    "resolved",
    "closed",
]
ComplaintChannel = Literal[
    "email",
    "phone",
    "web",
    "chat",
    "social",
    "in_person",
    "other",
]
ApprovalDecision = Literal["approved", "rejected"]
LanguageCode = Literal["en", "ar", "mixed", "unknown"]
LLMStatusLiteral = Literal[
    "not_used",
    "used",
    "not_configured",
    "unavailable",
    "rate_limited",
    "timeout",
    "error",
    "invalid_output",
    "fallback",
]

AI_ADVISORY_NOTICE: str = (
    "AI-generated, advisory only; review before use. "
    "Classification, priority, routing, and lifecycle decisions remain deterministic and human-governed."
)

FORBIDDEN_APPROVER_IDS = frozenset(
    {
        "agent",
        "agent_03",
        "ai",
        "auto",
        "automated",
        "bot",
        "llm",
        "self",
        "system",
    }
)


class AttachmentMetadata(BaseModel):
    """Metadata-only representation of a complaint attachment (no file bytes)."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=255, description="Attachment filename")
    content_type: Optional[str] = Field(
        default=None, max_length=120, description="Optional MIME type"
    )
    size_bytes: Optional[int] = Field(
        default=None, ge=0, description="Optional file size in bytes"
    )

    @model_validator(mode="before")
    @classmethod
    def coerce_string_filename(cls, value: Any) -> Any:
        if isinstance(value, str):
            return {"name": value}
        if isinstance(value, dict) and ("content" in value or "bytes" in value or "data" in value):
            raise ValueError(
                "Attachments accept metadata only (name, content_type, size_bytes); "
                "file content processing is not supported."
            )
        return value

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Attachment name cannot be empty.")
        return cleaned


class Agent03Input(BaseModel):
    """Validated input schema for Agent 03 (Customer Complaints).

    Supports three explicit actions:
      - ``submit`` (default): classify, prioritize, route, and record a complaint.
      - ``transition_status``: move an existing complaint to an allowed next state.
      - ``record_approval``: record a human reviewer's decision on an escalated complaint.
    """

    model_config = ConfigDict(extra="forbid")

    action: ComplaintAction = Field(
        default="submit",
        description="Operation to perform: submit, transition_status, or record_approval.",
    )

    # --- Fields for action == "submit" ---
    customer_name: Optional[str] = Field(
        default=None,
        max_length=MAX_CONTACT_LENGTH,
        description="Optional customer name (never logged or sent to LLM).",
    )
    customer_contact: Optional[str] = Field(
        default=None,
        max_length=MAX_CONTACT_LENGTH,
        description="Optional customer contact info (never logged or sent to LLM).",
    )
    channel: ComplaintChannel = Field(
        default="web",
        description="Channel where the complaint arrived.",
    )
    subject: str = Field(
        default="",
        max_length=MAX_SUBJECT_LENGTH,
        description="Short complaint subject or title.",
    )
    message: Optional[str] = Field(
        default=None,
        description="Complaint message text (required for submit).",
    )
    attachments: List[AttachmentMetadata] = Field(
        default_factory=list,
        max_length=MAX_ATTACHMENTS,
        description="Optional list of attachment names/metadata (no file processing).",
    )
    date: Optional[str] = Field(
        default=None,
        description="Optional complaint date in ISO-8601 format (e.g. 2026-12-05).",
    )
    use_llm: bool = Field(
        default=False,
        description=(
            "Optional opt-in AI assist for neutral summary and draft reply "
            "(submit action only; deterministic triage never depends on the LLM)."
        ),
    )

    # --- Fields for action == "transition_status" or "record_approval" ---
    complaint_id: Optional[str] = Field(
        default=None,
        max_length=64,
        description="Target complaint ID for status transitions or approval recording.",
    )
    target_status: Optional[ComplaintStatus] = Field(
        default=None,
        description="Target lifecycle state when action='transition_status'.",
    )
    actor: Optional[str] = Field(
        default=None,
        max_length=120,
        description="Human operator or department performing a status transition.",
    )
    # Note: approved_by records the declared reviewer identity; it is not
    # authenticated until platform login/auth exists.
    approved_by: Optional[str] = Field(
        default=None,
        max_length=120,
        description="Human reviewer recording an escalation decision (never the agent).",
    )
    decision: Optional[ApprovalDecision] = Field(
        default=None,
        description="Human decision ('approved' or 'rejected') when action='record_approval'.",
    )
    note: Optional[str] = Field(
        default=None,
        max_length=MAX_NOTE_LENGTH,
        description=(
            "Optional reviewer or transition note (free text stored for audit; "
            "must not contain customer personal data)."
        ),
    )

    @field_validator("channel", mode="before")
    @classmethod
    def normalize_channel(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("subject", mode="before")
    @classmethod
    def normalize_subject(cls, value: Any) -> str:
        if value is None:
            return ""
        if not isinstance(value, str):
            raise ValueError("subject must be a string.")
        return value.strip()

    @field_validator("date")
    @classmethod
    def validate_iso_date(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        normalized = cleaned[:-1] + "+00:00" if cleaned.endswith("Z") else cleaned
        try:
            datetime.fromisoformat(normalized)
        except ValueError as exc:
            raise ValueError(
                "date must be a valid ISO-8601 date or datetime string "
                "(e.g. '2026-12-05' or '2026-12-05T10:30:00Z')."
            ) from exc
        return cleaned

    @field_validator("complaint_id", "actor", "approved_by", "note", mode="before")
    @classmethod
    def strip_optional_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            cleaned = value.strip()
            return cleaned or None
        return value

    @model_validator(mode="after")
    def validate_action_requirements(self) -> "Agent03Input":
        if self.action == "submit":
            if self.message is None or not isinstance(self.message, str):
                raise ValueError("message is required when submitting a complaint.")
            cleaned_message = self.message.strip()
            if not cleaned_message:
                raise ValueError("Complaint message cannot be empty.")
            if len(cleaned_message) > MAX_MESSAGE_LENGTH:
                raise ValueError(
                    f"Complaint message exceeds maximum length of {MAX_MESSAGE_LENGTH} characters."
                )
            self.message = cleaned_message
        elif self.action == "transition_status":
            if not self.complaint_id:
                raise ValueError("complaint_id is required when action='transition_status'.")
            if not self.target_status:
                raise ValueError("target_status is required when action='transition_status'.")
        elif self.action == "record_approval":
            if not self.complaint_id:
                raise ValueError("complaint_id is required when action='record_approval'.")
            if not self.approved_by:
                raise ValueError(
                    "approved_by is required when action='record_approval' "
                    "and must identify a human reviewer."
                )
            if self.approved_by.lower() in FORBIDDEN_APPROVER_IDS:
                raise ValueError(
                    "Self-approval is not allowed: approved_by must be a human reviewer, "
                    "not an automated agent or system identifier."
                )
            if not self.decision:
                raise ValueError(
                    "decision ('approved' or 'rejected') is required when action='record_approval'."
                )
        return self


class StatusHistoryEntry(BaseModel):
    """Single lifecycle transition entry for a complaint."""

    status: ComplaintStatus
    at: str
    by: str
    # Note is free text kept for audit; callers must not put customer PII here.
    note: Optional[str] = None


class ApprovalRecord(BaseModel):
    """Recorded human decision for an escalated complaint."""

    required: bool = True
    status: Literal["pending", "approved", "rejected"] = "pending"
    # Note: approved_by records the declared reviewer identity; it is not
    # authenticated until platform login/auth exists.
    approved_by: Optional[str] = None
    decision: Optional[ApprovalDecision] = None
    # Note is free text kept for audit; callers must not put customer PII here.
    note: Optional[str] = None
    recorded_at: Optional[str] = None


class Agent03Output(BaseModel):
    """Structured output schema for Agent 03 (Customer Complaints)."""

    agent_id: str = "agent_03"
    action: ComplaintAction
    complaint_id: str
    category: str
    category_reason: str
    priority: ComplaintPriority
    priority_reason: str
    department: str
    department_reason: str = ""
    suggested_next_action: str
    status: ComplaintStatus
    escalation_required: bool
    escalation_reason: Optional[str] = None
    needs_human_review: bool = False
    duplicate_hint: Optional[str] = None
    approval_record: Optional[ApprovalRecord] = None
    status_history: List[StatusHistoryEntry] = Field(default_factory=list)
    channel: ComplaintChannel = "web"
    received_date: Optional[str] = None
    language_detected: LanguageCode = "unknown"
    abusive_language_detected: bool = False
    analysis_source: str = "deterministic_rules"
    kilo_gateway_used: bool = False
    llm_status: LLMStatusLiteral = "not_used"
    ai_summary: Optional[str] = None
    ai_draft_reply: Optional[str] = None
    ai_advisory_notice: Optional[str] = None
    message: str
    implemented: bool = False


class CategoryRule(BaseModel):
    """Customizable complaint category routing rule."""

    category: str = Field(..., min_length=1)
    department: str = Field(..., min_length=1)
    keywords_en: List[str] = Field(default_factory=list)
    keywords_ar: List[str] = Field(default_factory=list)
    default_priority: ComplaintPriority = "medium"
    suggested_next_action: str = Field(..., min_length=1)


class PriorityRule(BaseModel):
    """Customizable priority rule based on keywords or criteria."""

    priority: ComplaintPriority
    keywords_en: List[str] = Field(default_factory=list)
    keywords_ar: List[str] = Field(default_factory=list)
    reason_template: str = Field(..., min_length=1)
    requires_escalation: bool = False


class ComplaintsConfig(BaseModel):
    """Central customizable configuration for complaint rules and lifecycle."""

    default_category: str = "other"
    default_department: str = "customer_support"
    default_priority: ComplaintPriority = "medium"
    default_suggested_action: str = (
        "Review complaint details, acknowledge receipt to the customer, "
        "and assign to a human reviewer for classification and follow-up."
    )
    ambiguous_reason: str = (
        "No configured category or priority keywords matched; routed for human review "
        "at medium priority instead of defaulting to low."
    )
    categories: List[CategoryRule] = Field(default_factory=list)
    priority_rules: List[PriorityRule] = Field(default_factory=list)
    escalation_priorities: List[ComplaintPriority] = Field(
        default_factory=lambda: ["urgent"]
    )
    abusive_keywords_en: List[str] = Field(default_factory=list)
    abusive_keywords_ar: List[str] = Field(default_factory=list)
    prompt_injection_patterns: List[str] = Field(default_factory=list)
    long_message_threshold: int = Field(default=1500, ge=100)
    duplicate_similarity_threshold: float = Field(default=0.65, ge=0.0, le=1.0)
    max_store_size: int = Field(default=500, ge=1)
    allowed_transitions: Dict[ComplaintStatus, List[ComplaintStatus]] = Field(
        default_factory=dict
    )


def format_validation_error(exc: ValidationError) -> str:
    """Turn a Pydantic ValidationError into a concise, readable error message."""
    messages: List[str] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ()) if part != "__root__")
        msg = err.get("msg", "Invalid value")
        # Strip Pydantic's 'Value error, ' prefix for cleaner messages.
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, "):]
        messages.append(f"{loc}: {msg}" if loc else msg)
    return "; ".join(messages)
