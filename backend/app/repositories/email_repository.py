"""Persistence for the Email Agent.

Uses the project's existing SQLAlchemy/PostgreSQL stack. The connection URL is
resolved from ``EMAIL_AGENT_DATABASE_URL`` first, then the platform
``DATABASE_URL``. When no PostgreSQL server is reachable and
``EMAIL_AGENT_ALLOW_SQLITE_FALLBACK`` is not disabled, the repository falls
back to a local SQLite file so the agent still runs on a laptop without
Docker. The active dialect is always reported by :meth:`status`, never
guessed by callers.
"""

from __future__ import annotations

import logging
import os
import re
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from sqlalchemy import Engine, create_engine, func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import get_settings
from app.models.email import Base, EmailRecord, utcnow

logger = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class DatabaseUnavailableError(RuntimeError):
    """Raised when neither the configured database nor the fallback works."""


def mask_url(url: str) -> str:
    """Hide credentials before a URL is logged or returned by the API."""
    return re.sub(r"//([^:/@]+):([^@]*)@", r"//\1:***@", url)


def _agent_settings():
    return get_settings().email_agent


def sqlite_path() -> Path:
    configured = os.getenv("EMAIL_AGENT_SQLITE_PATH") or _agent_settings().sqlite_path
    if configured:
        return Path(configured).expanduser().resolve()
    return BACKEND_ROOT / "data" / "email_agent.db"


def resolve_database_url() -> str:
    """Return the URL the agent should try first."""
    explicit = os.getenv("EMAIL_AGENT_DATABASE_URL") or _agent_settings().database_url
    if explicit:
        return explicit
    return get_settings().database.database_url


def _connect_args(url: str) -> dict[str, Any]:
    if url.startswith("sqlite"):
        return {"check_same_thread": False}
    # Fail fast instead of hanging for the default TCP timeout when the
    # local PostgreSQL container is not running.
    return {"connect_timeout": 3}


def _normalize_dt(value: Optional[datetime]) -> Optional[datetime]:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class EmailRepository:
    """CRUD and reporting queries over ``email_agent_emails``."""

    def __init__(self, database_url: Optional[str] = None) -> None:
        self._requested_url = database_url or resolve_database_url()
        self._engine: Optional[Engine] = None
        self._session_factory: Optional[sessionmaker[Session]] = None
        self._active_url: Optional[str] = None
        self._schema_ready = False

    # -- engine management ---------------------------------------------------
    def _candidates(self) -> list[str]:
        candidates = [self._requested_url]
        if (
            not self._requested_url.startswith("sqlite")
            and _agent_settings().allow_sqlite_fallback
        ):
            path = sqlite_path()
            path.parent.mkdir(parents=True, exist_ok=True)
            candidates.append(f"sqlite:///{path}")
        return candidates

    def _build_engine(self) -> Engine:
        errors: list[str] = []
        for url in self._candidates():
            try:
                engine = create_engine(
                    url,
                    future=True,
                    pool_pre_ping=True,
                    connect_args=_connect_args(url),
                )
                with engine.connect() as connection:
                    connection.execute(text("SELECT 1"))
            except Exception as exc:  # pragma: no cover - depends on environment
                errors.append(f"{mask_url(url)} -> {exc.__class__.__name__}")
                continue
            if url != self._requested_url:
                logger.warning(
                    "Email Agent: configured database unavailable (%s); using fallback %s",
                    mask_url(self._requested_url),
                    mask_url(url),
                )
            self._active_url = url
            self._session_factory = sessionmaker(
                bind=engine, expire_on_commit=False, future=True
            )
            return engine
        raise DatabaseUnavailableError(
            "No reachable database for the Email Agent. Tried: " + "; ".join(errors)
        )

    @property
    def engine(self) -> Engine:
        if self._engine is None:
            self._engine = self._build_engine()
        return self._engine

    @property
    def active_url(self) -> str:
        if self._active_url is None:
            _ = self.engine
        return self._active_url or self._requested_url

    @property
    def dialect(self) -> str:
        return self.engine.dialect.name

    @contextmanager
    def session(self) -> Iterator[Session]:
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

    def init_schema(self) -> dict[str, Any]:
        """Create the agent's tables when they do not exist (idempotent)."""
        Base.metadata.create_all(self.engine)
        self._schema_ready = True
        return {"created": True, "dialect": self.dialect, "url": mask_url(self.active_url)}

    def status(self) -> dict[str, Any]:
        """Report connectivity truthfully instead of assuming it works."""
        try:
            with self.session() as session:
                session.execute(text("SELECT 1"))
                total = session.scalar(select(func.count()).select_from(EmailRecord)) or 0
            return {
                "configured": True,
                "dialect": self.dialect,
                "url": mask_url(self.active_url),
                "fallback_in_use": self.active_url != self._requested_url,
                "reachable": True,
                "emails_stored": int(total),
            }
        except Exception as exc:
            return {
                "configured": False,
                "dialect": None,
                "url": mask_url(self._requested_url),
                "fallback_in_use": False,
                "reachable": False,
                "error": f"{exc.__class__.__name__}: {exc}",
            }

    # -- writes --------------------------------------------------------------
    def add_email(self, payload: dict[str, Any]) -> tuple[EmailRecord, bool]:
        """Insert an email unless its stable key already exists.

        Returns ``(record, created)`` where ``created`` is False for a
        duplicate so callers can report it instead of processing twice.
        """
        with self.session() as session:
            existing = session.scalar(
                select(EmailRecord).where(EmailRecord.email_key == payload["email_key"])
            )
            if existing is not None:
                return existing, False
            record = EmailRecord(**payload)
            session.add(record)
            session.flush()
            session.refresh(record)
            return record, True

    def save_analysis(self, email_id: str, analysis: dict[str, Any]) -> Optional[EmailRecord]:
        with self.session() as session:
            record = session.scalar(
                select(EmailRecord).where(EmailRecord.email_id == email_id)
            )
            if record is None:
                return None
            for field, value in analysis.items():
                if hasattr(record, field):
                    setattr(record, field, value)
            record.updated_at = utcnow()
            session.flush()
            session.refresh(record)
            return record

    def mark_failed(self, email_id: str, message: str) -> None:
        with self.session() as session:
            record = session.scalar(
                select(EmailRecord).where(EmailRecord.email_id == email_id)
            )
            if record is None:
                return
            record.processing_status = "failed"
            record.processing_error = message[:2000]
            record.processing_attempts = (record.processing_attempts or 0) + 1
            record.updated_at = utcnow()

    def recompute_ranks(self) -> int:
        """Assign 1..N ranks: priority first, then nearest deadline, then newest."""
        from app.agents.agent_01.priority import priority_rank_value

        with self.session() as session:
            records = list(session.scalars(select(EmailRecord)))
            processed = [r for r in records if r.processing_status == "processed"]

            def sort_key(record: EmailRecord) -> tuple:
                days = record.next_deadline_days
                received = _normalize_dt(record.received_at) or datetime.min.replace(
                    tzinfo=timezone.utc
                )
                return (
                    -priority_rank_value(record.priority),
                    days if days is not None else 1e9,
                    -received.timestamp(),
                )

            processed.sort(key=sort_key)
            for index, record in enumerate(processed, start=1):
                record.rank = index
            session.flush()
            return len(processed)

    # -- reads ---------------------------------------------------------------
    def get(self, email_id: str) -> Optional[EmailRecord]:
        with self.session() as session:
            return session.scalar(
                select(EmailRecord).where(EmailRecord.email_id == email_id)
            )

    def get_by_key(self, email_key: str) -> Optional[EmailRecord]:
        with self.session() as session:
            return session.scalar(
                select(EmailRecord).where(EmailRecord.email_key == email_key)
            )

    def list_emails(
        self,
        *,
        priority: Optional[str] = None,
        processing_status: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 100,
        ranked: bool = False,
    ) -> list[EmailRecord]:
        statement = select(EmailRecord)
        if priority:
            statement = statement.where(EmailRecord.priority == priority.upper())
        if processing_status:
            statement = statement.where(EmailRecord.processing_status == processing_status)
        if search:
            pattern = f"%{search.strip()}%"
            statement = statement.where(
                EmailRecord.subject.ilike(pattern)
                | EmailRecord.sender.ilike(pattern)
                | EmailRecord.body.ilike(pattern)
            )
        if ranked:
            statement = statement.order_by(
                EmailRecord.rank.is_(None), EmailRecord.rank, EmailRecord.received_at.desc()
            )
        else:
            statement = statement.order_by(EmailRecord.received_at.desc())
        statement = statement.limit(max(1, min(limit, 500)))
        with self.session() as session:
            return list(session.scalars(statement))

    def pending(self, limit: int = 50) -> list[EmailRecord]:
        statement = (
            select(EmailRecord)
            .where(EmailRecord.processing_status.in_(("imported", "failed")))
            .order_by(EmailRecord.received_at.asc())
            .limit(max(1, min(limit, 200)))
        )
        with self.session() as session:
            return list(session.scalars(statement))

    def priority_counts(self) -> dict[str, int]:
        with self.session() as session:
            rows = session.execute(
                select(EmailRecord.priority, func.count())
                .where(EmailRecord.processing_status == "processed")
                .group_by(EmailRecord.priority)
            ).all()
        counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
        for priority, count in rows:
            if priority in counts:
                counts[priority] = int(count)
        return counts

    def totals(self) -> dict[str, int]:
        with self.session() as session:
            total = session.scalar(select(func.count()).select_from(EmailRecord)) or 0
            processed = session.scalar(
                select(func.count())
                .select_from(EmailRecord)
                .where(EmailRecord.processing_status == "processed")
            ) or 0
            pending = session.scalar(
                select(func.count())
                .select_from(EmailRecord)
                .where(EmailRecord.processing_status == "imported")
            ) or 0
            failed = session.scalar(
                select(func.count())
                .select_from(EmailRecord)
                .where(EmailRecord.processing_status == "failed")
            ) or 0
        return {
            "total": int(total),
            "processed": int(processed),
            "pending": int(pending),
            "failed": int(failed),
        }

    def clear_all(self) -> int:
        """Delete every stored email. Used by tests and the reset endpoint."""
        with self.session() as session:
            count = session.scalar(select(func.count()).select_from(EmailRecord)) or 0
            session.query(EmailRecord).delete()
            return int(count)


_repository: Optional[EmailRepository] = None


def get_email_repository() -> EmailRepository:
    global _repository
    if _repository is None:
        _repository = EmailRepository()
    return _repository


def reset_email_repository() -> None:
    """Drop the cached repository (tests switch database URLs)."""
    global _repository
    _repository = None


def serialize(record: EmailRecord) -> dict[str, Any]:
    """Convert a record into a JSON-safe dict for the API and the dashboard."""
    received = _normalize_dt(record.received_at)
    processed = _normalize_dt(record.processed_at)
    next_deadline = _normalize_dt(record.next_deadline_at)
    return {
        "email_id": record.email_id,
        "message_id": record.message_id,
        "thread_id": record.thread_id,
        "sender": record.sender,
        "sender_name": record.sender_name,
        "recipient": record.recipient,
        "subject": record.subject or "",
        "body": record.body or "",
        "received_at": received.isoformat() if received else None,
        "summary": record.summary,
        "main_topic": record.main_topic,
        "key_points": list(record.key_points or []),
        "deadlines": list(record.deadlines or []),
        "next_deadline_at": next_deadline.isoformat() if next_deadline else None,
        "next_deadline_days": record.next_deadline_days,
        "required_action": record.required_action,
        "reply_required": bool(record.reply_required) if record.reply_required is not None else None,
        "priority": record.priority,
        "priority_score": record.priority_score,
        "priority_explanation": record.priority_explanation,
        "priority_signals": list(record.priority_signals or []),
        "confidence": record.confidence,
        "language": record.language,
        "engine": record.engine,
        "llm_status": record.llm_status,
        "content_missing": bool(record.content_missing),
        "processing_status": record.processing_status,
        "processing_error": record.processing_error,
        "processing_attempts": record.processing_attempts,
        "rank": record.rank,
        "processed_at": processed.isoformat() if processed else None,
    }
