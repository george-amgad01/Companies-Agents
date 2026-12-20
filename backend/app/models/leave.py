"""SQLAlchemy models owned by Agent 02 (leave management).

Tables are namespaced with the ``leave_`` prefix, matching the pattern used by
``app.models.email`` and ``app.models.meeting``. This module owns a private
declarative base; it never reuses or modifies another agent's tables.

All monetary/day quantities use float "days" with explicit invariants enforced
in the service layer and (where portable) by check constraints. The ledger is
append-only from the application's perspective; corrections are new rows.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base for Agent 02's leave tables."""


class LeaveTeam(Base):
    __tablename__ = "leave_teams"

    team_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    lead_employee_id: Mapped[Optional[str]] = mapped_column(String(64))
    source_system: Mapped[str] = mapped_column(String(64), default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveEmployee(Base):
    __tablename__ = "leave_employees"
    __table_args__ = (
        Index("ix_leave_employees_team", "team_id"),
    )

    employee_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    team_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("leave_teams.team_id"), nullable=True
    )
    role_code: Mapped[Optional[str]] = mapped_column(String(64))
    employment_status: Mapped[str] = mapped_column(String(32), default="active")
    hire_date: Mapped[Optional[date]] = mapped_column(Date)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    email: Mapped[Optional[str]] = mapped_column(String(320))
    source_system: Mapped[str] = mapped_column(String(64), default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveType(Base):
    __tablename__ = "leave_types"

    code: Mapped[str] = mapped_column(String(64), primary_key=True)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    requires_document: Mapped[bool] = mapped_column(Boolean, default=False)
    sensitive: Mapped[bool] = mapped_column(Boolean, default=False)


class LeavePolicyVersion(Base):
    __tablename__ = "leave_policy_versions"
    __table_args__ = (
        UniqueConstraint("type_code", "version", name="uq_leave_policy_type_version"),
        CheckConstraint("effective_to IS NULL OR effective_to >= effective_from",
                        name="ck_leave_policy_effective_dates"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    type_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_types.code"), nullable=False
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date)
    accrual_mode: Mapped[str] = mapped_column(String(32), default="monthly")
    rules: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    approved_by: Mapped[Optional[str]] = mapped_column(String(120))
    source: Mapped[str] = mapped_column(String(200), default="unapproved")
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveRequest(Base):
    __tablename__ = "leave_requests"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_leave_request_idempotency"),
        Index("ix_leave_request_employee_status", "employee_id", "status"),
        Index("ix_leave_request_dates", "start_date", "end_date"),
    )

    request_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    employee_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_employees.employee_id"), nullable=False
    )
    type_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_types.code"), nullable=False
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    working_days: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(32), default="SUBMITTED", index=True)
    policy_version_id: Mapped[Optional[str]] = mapped_column(String(64))
    conflict_group_id: Mapped[Optional[str]] = mapped_column(String(64))
    conversation_id: Mapped[Optional[str]] = mapped_column(String(64))
    reason: Mapped[Optional[str]] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class LeaveBalanceSummary(Base):
    """Derived cache; the ledger is authoritative. Reconcile periodically."""

    __tablename__ = "leave_balance_summaries"
    __table_args__ = (
        UniqueConstraint("employee_id", "type_code", name="uq_leave_balance_employee_type"),
        CheckConstraint("available >= 0", name="ck_leave_balance_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_employees.employee_id"), nullable=False
    )
    type_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_types.code"), nullable=False
    )
    available: Mapped[float] = mapped_column(Float, default=0.0)
    reserved: Mapped[float] = mapped_column(Float, default=0.0)
    consumed: Mapped[float] = mapped_column(Float, default=0.0)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveLedger(Base):
    """Append-only posting. Never update a row; corrections are new rows."""

    __tablename__ = "leave_ledger"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_leave_ledger_idempotency"),
        CheckConstraint(
            "entry_type IN ('GRANT','RESERVE','RELEASE','CONSUME','ADJUSTMENT','REVERSAL')",
            name="ck_leave_ledger_entry_type",
        ),
        Index("ix_leave_ledger_employee_type", "employee_id", "type_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_employees.employee_id"), nullable=False
    )
    type_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_types.code"), nullable=False
    )
    entry_type: Mapped[str] = mapped_column(String(16), nullable=False)
    delta_available: Mapped[float] = mapped_column(Float, default=0.0)
    delta_reserved: Mapped[float] = mapped_column(Float, default=0.0)
    delta_consumed: Mapped[float] = mapped_column(Float, default=0.0)
    request_id: Mapped[Optional[str]] = mapped_column(
        String(64), ForeignKey("leave_requests.request_id")
    )
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    actor: Mapped[str] = mapped_column(String(120), default="agent_02_exec")
    entry_metadata: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveCoverageRule(Base):
    __tablename__ = "leave_coverage_rules"
    __table_args__ = (
        UniqueConstraint("team_id", "effective_from", name="uq_leave_coverage_team_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_teams.team_id"), nullable=False
    )
    min_coverage: Mapped[int] = mapped_column(Integer, nullable=False)
    critical_roles: Mapped[list[str]] = mapped_column(JSON, default=list)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date)
    source: Mapped[str] = mapped_column(String(200), default="unapproved")
    approved: Mapped[bool] = mapped_column(Boolean, default=False)


class LeaveCompanyHoliday(Base):
    __tablename__ = "leave_company_holidays"
    __table_args__ = (UniqueConstraint("holiday_date", "region", name="uq_leave_holiday_date_region"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    holiday_date: Mapped[date] = mapped_column(Date, nullable=False)
    region: Mapped[str] = mapped_column(String(64), default="default")
    label: Mapped[Optional[str]] = mapped_column(String(200))
    effective_version: Mapped[str] = mapped_column(String(32), default="v1")


class LeaveConflictGroup(Base):
    __tablename__ = "leave_conflict_groups"
    __table_args__ = (Index("ix_leave_conflict_group_dates", "window_start", "window_end"),)

    group_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    team_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_teams.team_id"), nullable=False
    )
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="OPEN")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveConflictCandidate(Base):
    __tablename__ = "leave_conflict_candidates"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    group_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_conflict_groups.group_id"), nullable=False
    )
    allocation: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    weights_version: Mapped[str] = mapped_column(String(32), default="v1")
    selected: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveDecisionRecord(Base):
    __tablename__ = "leave_decision_records"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_leave_decision_idempotency"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_requests.request_id"), nullable=False
    )
    level: Mapped[str] = mapped_column(String(32), nullable=False)
    candidate_id: Mapped[Optional[str]] = mapped_column(String(64))
    explanation: Mapped[Optional[str]] = mapped_column(Text)
    policy_version: Mapped[Optional[str]] = mapped_column(String(64))
    weights_version: Mapped[Optional[str]] = mapped_column(String(32))
    prompt_version: Mapped[Optional[str]] = mapped_column(String(64))
    model: Mapped[Optional[str]] = mapped_column(String(120))
    llm_status: Mapped[Optional[str]] = mapped_column(String(32))
    validator_result: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    actor: Mapped[str] = mapped_column(String(120), default="agent_02_exec")
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveCancellationRequest(Base):
    __tablename__ = "leave_cancellation_requests"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_leave_cancel_idempotency"),)

    cancellation_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_requests.request_id"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), default="CANCEL_PENDING")
    unused_days: Mapped[float] = mapped_column(Float, default=0.0)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class LeaveAppeal(Base):
    __tablename__ = "leave_appeals"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_leave_appeal_idempotency"),)

    appeal_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    request_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_requests.request_id"), nullable=False
    )
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="APPEAL_SUBMITTED")
    reviewer: Mapped[Optional[str]] = mapped_column(String(120))
    decision: Mapped[Optional[str]] = mapped_column(String(32))
    original_decision_id: Mapped[Optional[str]] = mapped_column(String(64))
    idempotency_key: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class LeaveApprovalHistory(Base):
    __tablename__ = "leave_approval_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("leave_requests.request_id"), nullable=False
    )
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text)
    policy_version: Mapped[Optional[str]] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveAuditEvent(Base):
    __tablename__ = "leave_audit_events"
    __table_args__ = (Index("ix_leave_audit_entity", "entity_type", "entity_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str] = mapped_column(String(120), nullable=False)
    context: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveOutbox(Base):
    __tablename__ = "leave_outbox"
    __table_args__ = (
        UniqueConstraint("event_id", name="uq_leave_outbox_event_id"),
        Index("ix_leave_outbox_status_available", "status", "available_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(32), default="PENDING")
    claimed_by: Mapped[Optional[str]] = mapped_column(String(120))
    claim_token: Mapped[Optional[str]] = mapped_column(String(120))
    lease_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_error: Mapped[Optional[str]] = mapped_column(Text)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveIdempotency(Base):
    __tablename__ = "leave_idempotency"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    scope: Mapped[str] = mapped_column(String(64), nullable=False)
    result_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LeaveWorkerHeartbeat(Base):
    """Last successful poll of each outbox worker (readiness signal)."""

    __tablename__ = "leave_worker_heartbeats"

    worker_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    processed: Mapped[int] = mapped_column(Integer, default=0)


class LeaveRuntimeConfig(Base):
    """DB-backed autonomy mode and kill switch (read on every decision)."""

    __tablename__ = "leave_runtime_config"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(String(120))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class LeaveConflictSettings(Base):
    """Versioned priority weights and conflict-window configuration."""

    __tablename__ = "leave_conflict_settings"
    __table_args__ = (
        UniqueConstraint("version", name="uq_leave_conflict_settings_version"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    weights: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    window_minutes: Mapped[int] = mapped_column(Integer, default=15)
    deterministic_fallback_allowed: Mapped[bool] = mapped_column(Boolean, default=False)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
