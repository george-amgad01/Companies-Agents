"""Persistence for Agent 02 (leave management).

Follows the platform's existing repository pattern: PostgreSQL first with an
optional local SQLite fallback for laptop/test use. Business writes always go
through short, explicit transactions; the ledger is append-only; idempotency
is database-enforced by unique constraints.
"""

from __future__ import annotations

import logging
import os
import re
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterator, Optional

from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import get_settings
from app.models.leave import (
    Base,
    LeaveAppeal,
    LeaveApprovalHistory,
    LeaveAuditEvent,
    LeaveBalanceSummary,
    LeaveCancellationRequest,
    LeaveCompanyHoliday,
    LeaveConflictCandidate,
    LeaveConflictGroup,
    LeaveConflictSettings,
    LeaveCoverageRule,
    LeaveDecisionRecord,
    LeaveEmployee,
    LeaveIdempotency,
    LeaveLedger,
    LeaveWorkerHeartbeat,
    LeaveOutbox,
    LeavePolicyVersion,
    LeaveRequest,
    LeaveRuntimeConfig,
    LeaveTeam,
    LeaveType,
    utcnow,
)

logger = logging.getLogger(__name__)
BACKEND_ROOT = Path(__file__).resolve().parents[2]

DEFAULTS = {
    "autonomy_mode": "simulation",  # simulation|shadow|limited|controlled|off
    "autonomy_kill_switch": "off",
}


def mask_url(url: str) -> str:
    return re.sub(r"//([^:/@]+):([^@]*)@", r"//\1:***@", url)


def _connect_args(url: str) -> dict[str, Any]:
    if url.startswith("sqlite"):
        return {"check_same_thread": False}
    return {"connect_timeout": 3}


class LeaveRepository:
    def __init__(self, database_url: Optional[str] = None) -> None:
        self._requested_url = database_url or self._resolve_url()
        self._engine = None
        self._session_factory: Optional[sessionmaker[Session]] = None
        self._active_url: Optional[str] = None
        self._schema_ready = False

    @staticmethod
    def _resolve_url() -> str:
        settings = get_settings()
        return (
            os.getenv("LEAVE_AGENT_DATABASE_URL")
            or settings.leave_agent.database_url
            or settings.database.database_url
        )

    def _candidates(self) -> list[str]:
        candidates = [self._requested_url]
        allow = os.getenv("LEAVE_AGENT_ALLOW_SQLITE_FALLBACK", "true").lower() == "true"
        if not self._requested_url.startswith("sqlite") and allow:
            configured = os.getenv("LEAVE_AGENT_SQLITE_PATH") or get_settings().leave_agent.sqlite_path
            path = (
                Path(configured).expanduser().resolve()
                if configured
                else BACKEND_ROOT / "data" / "leave_agent.db"
            )
            path.parent.mkdir(parents=True, exist_ok=True)
            candidates.append(f"sqlite:///{path}")
        return candidates

    def _build_engine(self):
        from sqlalchemy import text

        errors: list[str] = []
        for url in self._candidates():
            try:
                engine = create_engine(
                    url, future=True, pool_pre_ping=True, connect_args=_connect_args(url)
                )
                with engine.connect() as connection:
                    connection.execute(text("SELECT 1"))
            except Exception as exc:
                errors.append(f"{mask_url(url)} -> {exc.__class__.__name__}")
                continue
            self._active_url = url
            self._session_factory = sessionmaker(
                bind=engine, expire_on_commit=False, future=True
            )
            return engine
        raise RuntimeError("No reachable database for Agent 02. Tried: " + "; ".join(errors))

    @property
    def engine(self):
        if self._engine is None:
            self._engine = self._build_engine()
        return self._engine

    @property
    def dialect(self) -> str:
        return self.engine.dialect.name

    def init_schema(self) -> None:
        Base.metadata.create_all(bind=self.engine)
        self._schema_ready = True
        with self.session_scope() as session:
            for key, value in DEFAULTS.items():
                if session.get(LeaveRuntimeConfig, key) is None:
                    session.add(LeaveRuntimeConfig(key=key, value=value))

    def status(self) -> dict[str, Any]:
        return {
            "reachable": self._active_url is not None or self._engine is not None,
            "dialect": self.engine.dialect.name,
            "schema_ready": self._schema_ready,
            "url": mask_url(self.active_url),
        }

    @property
    def active_url(self) -> str:
        if self._active_url is None:
            _ = self.engine
        return self._active_url or self._requested_url

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        if self._session_factory is None:
            _ = self.engine
        assert self._session_factory is not None
        session = self._session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def _lock(self, query, session: Session):
        """Apply FOR UPDATE only on databases that support row locks."""
        if self.dialect == "postgresql":
            return query.with_for_update()
        return query

    # -- master data ---------------------------------------------------------
    def get_employee(self, employee_id: str, session: Optional[Session] = None) -> Optional[LeaveEmployee]:
        if session is not None:
            return session.get(LeaveEmployee, employee_id)
        with self.session_scope() as s:
            return s.get(LeaveEmployee, employee_id)

    def list_leave_types(self, active_only: bool = True) -> list[str]:
        with self.session_scope() as s:
            stmt = select(LeaveType)
            if active_only:
                stmt = stmt.where(LeaveType.active.is_(True))
            return [row.code for row in s.scalars(stmt).all()]

    def resolve_leave_type(self, raw_type: str) -> str:
        """Map a natural-language leave type onto an active leave type code.

        Only canonicalizes known codes; unknown values are returned unchanged
        so the policy engine can fail closed.
        """
        cleaned = raw_type.strip().lower()
        for suffix in (" leave", " leave request", " request"):
            if cleaned.endswith(suffix):
                cleaned = cleaned[: -len(suffix)].strip()
        codes = self.list_leave_types()
        for code in codes:
            if cleaned == code.lower():
                return code
        return cleaned

    def upsert_employee(self, values: dict[str, Any]) -> LeaveEmployee:
        with self.session_scope() as s:
            employee = s.get(LeaveEmployee, values["employee_id"])
            if employee is None:
                employee = LeaveEmployee(**values)
                s.add(employee)
            else:
                for key, value in values.items():
                    setattr(employee, key, value)
            s.flush()
            return employee

    def upsert_team(self, values: dict[str, Any]) -> LeaveTeam:
        with self.session_scope() as s:
            team = s.get(LeaveTeam, values["team_id"])
            if team is None:
                team = LeaveTeam(**values)
                s.add(team)
            else:
                for key, value in values.items():
                    setattr(team, key, value)
            s.flush()
            return team

    # -- policy / calendar ---------------------------------------------------
    def get_policy(
        self, type_code: str, on_date: date, session: Optional[Session] = None
    ) -> Optional[LeavePolicyVersion]:
        stmt = (
            select(LeavePolicyVersion)
            .where(
                LeavePolicyVersion.type_code == type_code,
                LeavePolicyVersion.approved.is_(True),
                LeavePolicyVersion.effective_from <= on_date,
            )
            .order_by(LeavePolicyVersion.effective_from.desc())
        )
        if session is not None:
            return session.scalars(stmt).first()
        with self.session_scope() as s:
            return s.scalars(stmt).first()

    def create_policy_version(self, values: dict[str, Any]) -> LeavePolicyVersion:
        with self.session_scope() as s:
            policy = LeavePolicyVersion(**values)
            s.add(policy)
            s.flush()
            return policy

    def list_policies(self, type_code: Optional[str] = None) -> list[LeavePolicyVersion]:
        stmt = select(LeavePolicyVersion)
        if type_code:
            stmt = stmt.where(LeavePolicyVersion.type_code == type_code)
        with self.session_scope() as s:
            return list(s.scalars(stmt.order_by(LeavePolicyVersion.created_at)).all())

    def approve_policy(self, policy_id: str, approved_by: str) -> None:
        with self.session_scope() as s:
            policy = s.get(LeavePolicyVersion, policy_id)
            if policy is not None:
                policy.approved = True
                policy.approved_by = approved_by

    def get_coverage_rule(
        self, team_id: str, on_date: date, session: Optional[Session] = None
    ) -> Optional[LeaveCoverageRule]:
        stmt = (
            select(LeaveCoverageRule)
            .where(
                LeaveCoverageRule.team_id == team_id,
                LeaveCoverageRule.approved.is_(True),
                LeaveCoverageRule.effective_from <= on_date,
            )
            .order_by(LeaveCoverageRule.effective_from.desc())
        )
        if session is not None:
            return session.scalars(stmt).first()
        with self.session_scope() as s:
            return s.scalars(stmt).first()

    def get_holidays(
        self, start: date, end: date, region: str = "default"
    ) -> set[date]:
        with self.session_scope() as s:
            rows = s.scalars(
                select(LeaveCompanyHoliday).where(
                    LeaveCompanyHoliday.holiday_date >= start,
                    LeaveCompanyHoliday.holiday_date <= end,
                )
            ).all()
            return {
                row.holiday_date
                for row in rows
                if row.region in {"default", region}
            }

    def add_holiday(self, holiday_date: date, label: str, region: str = "default") -> None:
        with self.session_scope() as s:
            if s.scalars(
                select(LeaveCompanyHoliday).where(
                    LeaveCompanyHoliday.holiday_date == holiday_date,
                    LeaveCompanyHoliday.region == region,
                )
            ).first() is None:
                s.add(
                    LeaveCompanyHoliday(
                        holiday_date=holiday_date, region=region, label=label
                    )
                )

    # -- requests ------------------------------------------------------------
    def get_request(self, request_id: str, session: Optional[Session] = None) -> Optional[LeaveRequest]:
        if session is not None:
            return session.get(LeaveRequest, request_id)
        with self.session_scope() as s:
            return s.get(LeaveRequest, request_id)

    def find_request_by_idempotency(self, key: str) -> Optional[LeaveRequest]:
        with self.session_scope() as s:
            return s.scalars(
                select(LeaveRequest).where(LeaveRequest.idempotency_key == key)
            ).first()

    def list_requests(
        self,
        employee_id: Optional[str] = None,
        status: Optional[str] = None,
        start: Optional[date] = None,
        end: Optional[date] = None,
        limit: int = 100,
    ) -> list[LeaveRequest]:
        stmt = select(LeaveRequest)
        if employee_id:
            stmt = stmt.where(LeaveRequest.employee_id == employee_id)
        if status:
            stmt = stmt.where(LeaveRequest.status == status)
        if start:
            stmt = stmt.where(LeaveRequest.end_date >= start)
        if end:
            stmt = stmt.where(LeaveRequest.start_date <= end)
        with self.session_scope() as s:
            return list(s.scalars(stmt.order_by(LeaveRequest.submitted_at).limit(limit)).all())

    def active_requests_for_range(self, start: date, end: date) -> list[LeaveRequest]:
        with self.session_scope() as s:
            return list(
                s.scalars(
                    select(LeaveRequest).where(
                        LeaveRequest.status.in_(["APPROVED", "IN_PROGRESS", "DECISION_PENDING"]),
                        LeaveRequest.start_date <= end,
                        LeaveRequest.end_date >= start,
                    )
                ).all()
            )

    # -- ledger & balances ---------------------------------------------------
    def get_balance(
        self, employee_id: str, type_code: str, session: Optional[Session] = None, *, lock: bool = False
    ) -> dict[str, Any]:
        def _read(s: Session) -> dict[str, Any]:
            query = select(LeaveBalanceSummary).where(
                LeaveBalanceSummary.employee_id == employee_id,
                LeaveBalanceSummary.type_code == type_code,
            )
            if lock:
                query = self._lock(query, s)
            row = s.scalars(query).first()
            if row is None:
                return {
                    "employee_id": employee_id,
                    "type_code": type_code,
                    "available": 0.0,
                    "reserved": 0.0,
                    "consumed": 0.0,
                }
            return {
                "employee_id": employee_id,
                "type_code": type_code,
                "available": float(row.available),
                "reserved": float(row.reserved),
                "consumed": float(row.consumed),
            }

        if session is not None:
            return _read(session)
        with self.session_scope() as s:
            return _read(s)

    def post_ledger(self, entries: list[dict[str, Any]], session: Session) -> list[LeaveLedger]:
        """Append postings; duplicate idempotency keys are skipped."""
        posted: list[LeaveLedger] = []
        for entry in entries:
            existing = session.scalars(
                select(LeaveLedger).where(LeaveLedger.idempotency_key == entry["idempotency_key"])
            ).first()
            if existing is not None:
                continue
            row = LeaveLedger(**entry)
            session.add(row)
            posted.append(row)
        session.flush()
        return posted

    def recompute_balance(
        self, employee_id: str, type_code: str, session: Session
    ) -> dict[str, Any]:
        rows = list(
            session.scalars(
                self._lock(
                    select(LeaveLedger).where(
                        LeaveLedger.employee_id == employee_id,
                        LeaveLedger.type_code == type_code,
                    ).order_by(LeaveLedger.id),
                    session,
                )
            ).all()
        )
        available = sum((r.delta_available for r in rows), 0.0)
        reserved = sum((r.delta_reserved for r in rows), 0.0)
        consumed = sum((r.delta_consumed for r in rows), 0.0)
        if available < -1e-9:
            raise ValueError("Ledger would produce a negative available balance")
        row = session.scalars(
            select(LeaveBalanceSummary).where(
                LeaveBalanceSummary.employee_id == employee_id,
                LeaveBalanceSummary.type_code == type_code,
            )
        ).first()
        if row is None:
            row = LeaveBalanceSummary(
                employee_id=employee_id, type_code=type_code
            )
            session.add(row)
        row.available = available
        row.reserved = reserved
        row.consumed = consumed
        row.as_of = utcnow()
        session.flush()
        return {
            "employee_id": employee_id,
            "type_code": type_code,
            "available": available,
            "reserved": reserved,
            "consumed": consumed,
        }

    def reconcile(self, employee_id: str, type_code: str) -> dict[str, Any]:
        with self.session_scope() as s:
            return self.recompute_balance(employee_id, type_code, s)

    def ledger_entries(self, employee_id: str, type_code: str) -> list[dict[str, Any]]:
        with self.session_scope() as s:
            rows = s.scalars(
                select(LeaveLedger)
                .where(
                    LeaveLedger.employee_id == employee_id,
                    LeaveLedger.type_code == type_code,
                )
                .order_by(LeaveLedger.id)
            ).all()
            return [
                {
                    "entry_type": r.entry_type,
                    "delta_available": r.delta_available,
                    "delta_reserved": r.delta_reserved,
                    "delta_consumed": r.delta_consumed,
                    "idempotency_key": r.idempotency_key,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]

    # -- decisions, audit, outbox, idempotency --------------------------------
    def create_decision_record(self, values: dict[str, Any]) -> LeaveDecisionRecord:
        with self.session_scope() as s:
            row = LeaveDecisionRecord(**values)
            s.add(row)
            s.flush()
            return row

    def get_decision_history(self, request_id: str) -> list[dict[str, Any]]:
        with self.session_scope() as s:
            rows = s.scalars(
                select(LeaveDecisionRecord)
                .where(LeaveDecisionRecord.request_id == request_id)
                .order_by(LeaveDecisionRecord.created_at)
            ).all()
            return [
                {
                    "id": r.id,
                    "level": r.level,
                    "candidate_id": r.candidate_id,
                    "explanation": r.explanation,
                    "policy_version": r.policy_version,
                    "weights_version": r.weights_version,
                    "actor": r.actor,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]

    def append_audit(
        self,
        entity_type: str,
        entity_id: str,
        event: str,
        actor: str,
        context: Optional[dict[str, Any]] = None,
        session: Optional[Session] = None,
    ) -> LeaveAuditEvent:
        row = LeaveAuditEvent(
            entity_type=entity_type,
            entity_id=entity_id,
            event=event,
            actor=actor,
            context=context or {},
        )
        if session is not None:
            session.add(row)
            return row
        with self.session_scope() as s:
            s.add(row)
            return row

    def enqueue_outbox(
        self,
        event_type: str,
        payload: dict[str, Any],
        session: Session,
        *,
        event_id: Optional[str] = None,
    ) -> LeaveOutbox:
        import uuid

        row = LeaveOutbox(
            event_id=event_id or f"evt_{uuid.uuid4().hex}",
            event_type=event_type,
            payload=payload,
            status="PENDING",
            available_at=utcnow(),
        )
        session.add(row)
        return row

    def get_idempotency(self, key: str) -> Optional[LeaveIdempotency]:
        with self.session_scope() as s:
            row = s.get(LeaveIdempotency, key)
            return row

    def save_idempotency_result(self, key: str, scope: str, snapshot: dict[str, Any]) -> None:
        with self.session_scope() as s:
            if s.get(LeaveIdempotency, key) is None:
                s.add(
                    LeaveIdempotency(key=key, scope=scope, result_snapshot=snapshot)
                )

    def run_idempotent(
        self, key: str, scope: str, operation: Callable[[], dict[str, Any]]
    ) -> dict[str, Any]:
        """Return the stored snapshot for a repeated key, else run once."""
        existing = self.get_idempotency(key)
        if existing is not None:
            result = dict(existing.result_snapshot)
            result["idempotent_replay"] = True
            return result
        try:
            result = operation()
        except IntegrityError:
            existing = self.get_idempotency(key)
            if existing is not None:
                replay = dict(existing.result_snapshot)
                replay["idempotent_replay"] = True
                return replay
            raise
        self.save_idempotency_result(key, scope, result)
        return result

    # -- conflict / cancellation / appeal ------------------------------------
    def create_conflict_group(self, values: dict[str, Any]) -> LeaveConflictGroup:
        with self.session_scope() as s:
            row = LeaveConflictGroup(**values)
            s.add(row)
            s.flush()
            return row

    def add_candidates(self, candidates: list[dict[str, Any]]) -> None:
        with self.session_scope() as s:
            for candidate in candidates:
                s.add(LeaveConflictCandidate(**candidate))

    def create_cancellation(self, values: dict[str, Any]) -> LeaveCancellationRequest:
        with self.session_scope() as s:
            row = LeaveCancellationRequest(**values)
            s.add(row)
            s.flush()
            return row

    def get_cancellation(self, cancellation_id: str) -> Optional[LeaveCancellationRequest]:
        with self.session_scope() as s:
            return s.get(LeaveCancellationRequest, cancellation_id)

    def create_appeal(self, values: dict[str, Any]) -> LeaveAppeal:
        with self.session_scope() as s:
            row = LeaveAppeal(**values)
            s.add(row)
            s.flush()
            return row

    def get_appeal(self, appeal_id: str) -> Optional[LeaveAppeal]:
        with self.session_scope() as s:
            return s.get(LeaveAppeal, appeal_id)

    def add_approval_history(self, values: dict[str, Any]) -> None:
        with self.session_scope() as s:
            s.add(LeaveApprovalHistory(**values))

    # -- runtime config / conflict settings ----------------------------------
    def get_config(self, key: str, default: Optional[str] = None) -> str:
        with self.session_scope() as s:
            row = s.get(LeaveRuntimeConfig, key)
            return row.value if row is not None else (default or DEFAULTS.get(key, ""))

    def set_config(self, key: str, value: str, actor: str) -> None:
        with self.session_scope() as s:
            row = s.get(LeaveRuntimeConfig, key)
            if row is None:
                row = LeaveRuntimeConfig(key=key, value=value, updated_by=actor)
                s.add(row)
            else:
                row.value = value
                row.updated_by = actor

    def get_conflict_settings(self, version: Optional[str] = None) -> Optional[LeaveConflictSettings]:
        with self.session_scope() as s:
            if version:
                return s.scalars(
                    select(LeaveConflictSettings).where(LeaveConflictSettings.version == version)
                ).first()
            return s.scalars(
                select(LeaveConflictSettings)
                .where(LeaveConflictSettings.approved.is_(True))
                .order_by(LeaveConflictSettings.id.desc())
            ).first()

    def create_conflict_settings(self, values: dict[str, Any]) -> LeaveConflictSettings:
        with self.session_scope() as s:
            row = LeaveConflictSettings(**values)
            s.add(row)
            s.flush()
            return row

    # -- operational readiness ----------------------------------------------
    def record_worker_heartbeat(self, worker_id: str, processed: int = 0) -> None:
        with self.session_scope() as s:
            row = s.get(LeaveWorkerHeartbeat, worker_id)
            if row is None:
                row = LeaveWorkerHeartbeat(worker_id=worker_id)
                s.add(row)
            row.last_seen_at = utcnow()
            row.processed = processed

    def worker_heartbeat(self) -> dict[str, Any]:
        with self.session_scope() as s:
            rows = list(s.scalars(select(LeaveWorkerHeartbeat)).all())
            if not rows:
                return {"workers": 0, "last_seen_at": None}
            latest = max(rows, key=lambda r: r.last_seen_at)
            return {
                "workers": len(rows),
                "last_seen_at": latest.last_seen_at.isoformat(),
            }

    def migrations_applied(self) -> bool:
        from sqlalchemy import inspect

        return bool(inspect(self.engine).has_table("leave_ledger"))

    # -- outbox claim / delivery ---------------------------------------------
    def claim_outbox(self, worker_id: str, limit: int = 10, lease_seconds: int = 60) -> list[LeaveOutbox]:
        now = datetime.now(timezone.utc)
        with self.session_scope() as s:
            query = select(LeaveOutbox).where(
                LeaveOutbox.status.in_(["PENDING", "PROCESSING"]),
                (LeaveOutbox.status == "PENDING")
                | (LeaveOutbox.lease_expires_at < now),
                LeaveOutbox.available_at <= now,
                (LeaveOutbox.delivered_at.is_(None)),
            ).order_by(LeaveOutbox.available_at).limit(limit)
            if self.dialect == "postgresql":
                query = query.with_for_update(skip_locked=True)
            rows = list(s.scalars(query).all())
            for row in rows:
                row.status = "PROCESSING"
                row.claimed_by = worker_id
                row.claim_token = f"{worker_id}:{uuid4()}"
                row.lease_expires_at = now + timedelta(seconds=lease_seconds)
                row.attempts += 1
            s.flush()
            return rows

    def complete_outbox(self, event_id: str, token: str) -> None:
        with self.session_scope() as s:
            row = s.scalars(
                select(LeaveOutbox).where(LeaveOutbox.event_id == event_id)
            ).first()
            if row is not None and row.claim_token == token:
                row.status = "DELIVERED"
                row.delivered_at = utcnow()
                row.last_error = None

    def fail_outbox(self, event_id: str, token: str, error: str, retry_seconds: int = 60) -> None:
        with self.session_scope() as s:
            row = s.scalars(
                select(LeaveOutbox).where(LeaveOutbox.event_id == event_id)
            ).first()
            if row is not None and row.claim_token == token:
                row.status = "PENDING"
                row.claimed_by = None
                row.claim_token = None
                row.lease_expires_at = None
                row.last_error = error[:1000]
                row.available_at = utcnow() + timedelta(seconds=retry_seconds)

    def outbox_stats(self) -> dict[str, Any]:
        with self.session_scope() as s:
            rows = s.scalars(select(LeaveOutbox)).all()
            return {
                "total": len(rows),
                "pending": sum(1 for r in rows if r.status == "PENDING"),
                "processing": sum(1 for r in rows if r.status == "PROCESSING"),
                "delivered": sum(1 for r in rows if r.status == "DELIVERED"),
            }


def uuid4() -> str:
    import uuid

    return uuid.uuid4().hex


_repository: Optional[LeaveRepository] = None


def get_leave_repository() -> LeaveRepository:
    global _repository
    if _repository is None:
        _repository = LeaveRepository()
    return _repository


def reset_leave_repository() -> None:
    global _repository
    _repository = None
