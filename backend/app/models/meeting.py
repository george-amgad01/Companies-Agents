"""SQLAlchemy models for the Meeting Agent (agent_06).

Tables are namespaced with the ``meeting_`` prefix (plus the pre-existing
``employee_action_tasks`` name) so they cannot collide with the Email
Agent's ``email_agent_*`` tables or any other platform table.

This module owns its declarative base, mirroring the pattern already used
by ``app.models.email``: each agent owns its schema and repository.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    """Timezone-aware UTC timestamp used as a column default."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base for the Meeting Agent's tables."""


class Meeting(Base):
    """A stored meeting transcript and its analysis summary."""

    __tablename__ = "meetings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    transcript: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )

    decisions: Mapped[list["MeetingDecision"]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )
    action_items: Mapped[list["MeetingActionItem"]] = relationship(
        back_populates="meeting", cascade="all, delete-orphan"
    )


class MeetingDecision(Base):
    """A decision explicitly stated in a meeting transcript."""

    __tablename__ = "meeting_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    meeting_id: Mapped[int] = mapped_column(
        ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    evidence: Mapped[str | None] = mapped_column(Text)

    meeting: Mapped["Meeting"] = relationship(back_populates="decisions")


class MeetingActionItem(Base):
    """An action item extracted from a meeting transcript."""

    __tablename__ = "meeting_action_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    meeting_id: Mapped[int] = mapped_column(
        ForeignKey("meetings.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    employee_name: Mapped[str | None] = mapped_column(String(255))
    deadline: Mapped[str | None] = mapped_column(String(100))
    confidence: Mapped[str] = mapped_column(String(20), nullable=False)
    evidence: Mapped[str | None] = mapped_column(Text)

    meeting: Mapped["Meeting"] = relationship(back_populates="action_items")


class EmployeeTask(Base):
    """An individual task assigned to an employee from a meeting action item."""

    __tablename__ = "employee_action_tasks"

    task_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    parent_task_id: Mapped[str] = mapped_column(String(64), nullable=False)
    meeting_action_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("meeting_action_items.id"), unique=True, nullable=True
    )
    agent_id: Mapped[str] = mapped_column(String(50), default="agent_06")
    task_type: Mapped[str] = mapped_column(
        String(50), default="employee_action_item"
    )

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    employee_name: Mapped[str | None] = mapped_column(String(255))
    employee_email: Mapped[str | None] = mapped_column(String(255))
    deadline: Mapped[str | None] = mapped_column(String(100))
    meeting_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    normalized_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    evidence: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[str | None] = mapped_column(String(20))

    employee_status: Mapped[str] = mapped_column(String(30), default="Unread")
    employee_comment: Mapped[str | None] = mapped_column(Text)
    employee_history: Mapped[list] = mapped_column(JSON, default=list)

    task_url: Mapped[str | None] = mapped_column(String(1000))
    notification_status: Mapped[str] = mapped_column(
        String(40), default="not_sent"
    )
    notification_message: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
