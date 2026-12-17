"""SQLAlchemy models for the Email Agent (agent_01).

Tables are namespaced with the ``email_agent_`` prefix so this agent never
overwrites, renames or collides with tables owned by the rest of the platform.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    """Timezone-aware UTC timestamp used as a column default."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base for the Email Agent's tables."""


class EmailRecord(Base):
    """One imported email plus its stored analysis.

    ``email_key`` is the stable identifier used to prevent duplicate
    processing; ``email_id`` is the short, URL-safe public identifier.
    """

    __tablename__ = "email_agent_emails"
    __table_args__ = (
        UniqueConstraint("email_id", name="uq_email_agent_emails_email_id"),
        UniqueConstraint("email_key", name="uq_email_agent_emails_email_key"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    email_key: Mapped[str] = mapped_column(String(200), nullable=False, index=True)

    message_id: Mapped[Optional[str]] = mapped_column(String(512))
    thread_id: Mapped[Optional[str]] = mapped_column(String(512))
    sender: Mapped[str] = mapped_column(String(320), nullable=False)
    sender_name: Mapped[Optional[str]] = mapped_column(String(200))
    recipient: Mapped[Optional[str]] = mapped_column(String(320))
    subject: Mapped[str] = mapped_column(String(998), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    # --- Analysis produced by the agent -------------------------------------
    summary: Mapped[Optional[str]] = mapped_column(Text)
    main_topic: Mapped[Optional[str]] = mapped_column(String(200))
    key_points: Mapped[Optional[list[str]]] = mapped_column(JSON)
    deadlines: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON)
    next_deadline_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    next_deadline_days: Mapped[Optional[float]] = mapped_column(Float)
    required_action: Mapped[Optional[str]] = mapped_column(Text)
    reply_required: Mapped[Optional[bool]] = mapped_column(Boolean)
    priority: Mapped[Optional[str]] = mapped_column(String(16), index=True)
    priority_rank: Mapped[Optional[int]] = mapped_column(Integer)
    priority_score: Mapped[Optional[float]] = mapped_column(Float)
    priority_explanation: Mapped[Optional[str]] = mapped_column(Text)
    priority_signals: Mapped[Optional[list[dict[str, Any]]]] = mapped_column(JSON)
    confidence: Mapped[Optional[float]] = mapped_column(Float)
    language: Mapped[Optional[str]] = mapped_column(String(8))
    engine: Mapped[Optional[str]] = mapped_column(String(32))
    llm_status: Mapped[Optional[str]] = mapped_column(String(32))
    content_missing: Mapped[Optional[bool]] = mapped_column(Boolean, default=False)

    # --- Processing bookkeeping --------------------------------------------
    processing_status: Mapped[str] = mapped_column(String(32), default="imported", index=True)
    processing_error: Mapped[Optional[str]] = mapped_column(Text)
    processing_attempts: Mapped[int] = mapped_column(Integer, default=0)
    rank: Mapped[Optional[int]] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
