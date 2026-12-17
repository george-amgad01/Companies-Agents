"""Persistence for the Meeting Agent (agent_06).

Uses the project's existing SQLAlchemy stack. The connection URL is resolved
from ``MEETING_AGENT_DATABASE_URL`` first, then the platform ``DATABASE_URL``.
When the configured database is unreachable and the SQLite fallback is not
disabled, a local SQLite file is used so the agent remains testable on a
laptop without Docker. No production data is written by this module by
default; tests point it at a temporary SQLite file.
"""

from __future__ import annotations

import logging
import os
import re
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator, Optional

from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.orm import Session, sessionmaker, selectinload

from app.config.settings import get_settings
from app.models.meeting import (
    Base,
    EmployeeTask,
    Meeting,
    MeetingActionItem,
    MeetingDecision,
)

logger = logging.getLogger(__name__)

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def mask_url(url: str) -> str:
    """Hide credentials before a URL is logged or returned by an API."""
    return re.sub(r"//([^:/@]+):([^@]*)@", r"//\1:***@", url)


def resolve_database_url() -> str:
    """Return the URL the Meeting Agent should try first."""
    return (
        os.getenv("MEETING_AGENT_DATABASE_URL")
        or get_settings().database.database_url
    )


def sqlite_path() -> Path:
    configured = os.getenv("MEETING_AGENT_SQLITE_PATH")
    if configured:
        return Path(configured).expanduser().resolve()
    return BACKEND_ROOT / "data" / "meeting_agent.db"


def _connect_args(url: str) -> dict[str, Any]:
    if url.startswith("sqlite"):
        return {"check_same_thread": False}
    return {"connect_timeout": 3}


def _task_to_dict(task: EmployeeTask) -> dict[str, Any]:
    """Convert an EmployeeTask row into the dict used by the orchestrator."""
    return {
        "task_id": task.task_id,
        "parent_task_id": task.parent_task_id,
        "meeting_action_item_id": task.meeting_action_item_id,
        "agent_id": task.agent_id,
        "task_type": task.task_type,
        "title": task.title,
        "employee_name": task.employee_name,
        "employee_email": task.employee_email,
        "deadline": task.deadline,
        "meeting_date": (
            task.meeting_date.isoformat() if task.meeting_date else None
        ),
        "normalized_deadline": (
            task.normalized_deadline.isoformat()
            if task.normalized_deadline
            else None
        ),
        "evidence": task.evidence,
        "confidence": task.confidence,
        "employee_status": task.employee_status,
        "employee_comment": task.employee_comment,
        "employee_history": task.employee_history or [],
        "task_url": task.task_url,
        "notification_status": task.notification_status,
        "notification_message": task.notification_message,
        "created_at": (
            task.created_at.isoformat() if task.created_at else None
        ),
        "updated_at": (
            task.updated_at.isoformat() if task.updated_at else None
        ),
    }


class MeetingRepository:
    """Meeting analysis and employee task persistence."""

    def __init__(self, database_url: Optional[str] = None) -> None:
        self._requested_url = database_url or resolve_database_url()
        self._engine: Optional[Engine] = None
        self._session_factory: Optional[sessionmaker[Session]] = None
        self._active_url: Optional[str] = None
        self._schema_ready = False

    # -- engine management ---------------------------------------------------
    def _candidates(self) -> list[str]:
        candidates = [self._requested_url]
        allow_fallback = os.getenv(
            "MEETING_AGENT_ALLOW_SQLITE_FALLBACK", "true"
        ).lower() == "true"
        if not self._requested_url.startswith("sqlite") and allow_fallback:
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
            except Exception as exc:
                errors.append(f"{mask_url(url)} -> {exc.__class__.__name__}")
                continue
            if url != self._requested_url:
                logger.warning(
                    "Meeting Agent: configured database unavailable (%s); "
                    "using fallback %s",
                    mask_url(self._requested_url),
                    mask_url(url),
                )
            self._active_url = url
            self._session_factory = sessionmaker(
                bind=engine, expire_on_commit=False, future=True
            )
            return engine
        raise RuntimeError(
            "No reachable database for the Meeting Agent. Tried: "
            + "; ".join(errors)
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

    def status(self) -> dict[str, Any]:
        return {
            "reachable": self._active_url is not None or self._engine is not None,
            "dialect": self.engine.dialect.name,
            "schema_ready": self._schema_ready,
        }

    def init_schema(self) -> None:
        """Create Meeting Agent tables when they are missing."""
        Base.metadata.create_all(bind=self.engine)
        self._schema_ready = True

    @contextmanager
    def session_scope(self) -> Iterator[Session]:
        """Provide a transactional session scope."""
        session = self._session_factory() if self._session_factory else Session(self.engine)
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # -- meetings ------------------------------------------------------------
    def save_meeting(self, transcript: str, analysis: dict[str, Any]) -> int:
        """Save a meeting analysis and return its ID."""
        with self.session_scope() as session:
            meeting = Meeting(
                transcript=transcript,
                summary=analysis["summary"],
            )
            for decision in analysis.get("decisions", []):
                meeting.decisions.append(
                    MeetingDecision(
                        description=decision["description"],
                        evidence=decision.get("evidence"),
                    )
                )
            for item in analysis.get("action_items", []):
                meeting.action_items.append(
                    MeetingActionItem(
                        title=item["title"],
                        employee_name=item.get("employee_name"),
                        deadline=item.get("deadline"),
                        confidence=item["confidence"],
                        evidence=item.get("evidence"),
                    )
                )
            session.add(meeting)
            session.flush()
            return int(meeting.id)

    def get_meeting(self, meeting_id: int) -> Optional[dict[str, Any]]:
        """Retrieve a meeting with its decisions and action items."""
        with self.session_scope() as session:
            meeting = (
                session.query(Meeting)
                .options(
                    selectinload(Meeting.decisions),
                    selectinload(Meeting.action_items),
                )
                .filter(Meeting.id == meeting_id)
                .first()
            )
            if meeting is None:
                return None
            return {
                "id": meeting.id,
                "transcript": meeting.transcript,
                "summary": meeting.summary,
                "created_at": (
                    meeting.created_at.isoformat()
                    if meeting.created_at
                    else None
                ),
                "decisions": [
                    {
                        "description": decision.description,
                        "evidence": decision.evidence,
                    }
                    for decision in meeting.decisions
                ],
                "action_items": [
                    {
                        "id": item.id,
                        "meeting_id": item.meeting_id,
                        "title": item.title,
                        "employee_name": item.employee_name,
                        "deadline": item.deadline,
                        "confidence": item.confidence,
                        "evidence": item.evidence,
                    }
                    for item in meeting.action_items
                ],
            }

    # -- employee tasks ------------------------------------------------------
    def save_employee_task(self, record: dict[str, Any]) -> bool:
        """Insert or update an employee action task."""
        try:
            with self.session_scope() as session:
                task = session.get(EmployeeTask, record["task_id"])
                if task is None:
                    task = EmployeeTask(
                        task_id=record["task_id"],
                        parent_task_id=(
                            record.get("parent_task_id") or record["task_id"]
                        ),
                        agent_id="agent_06",
                        task_type="employee_action_item",
                        title=record.get("title") or "Untitled task",
                    )
                    session.add(task)

                fields = (
                    "parent_task_id",
                    "meeting_action_item_id",
                    "task_type",
                    "title",
                    "employee_name",
                    "employee_email",
                    "deadline",
                    "evidence",
                    "confidence",
                    "employee_status",
                    "employee_comment",
                    "employee_history",
                    "task_url",
                    "notification_status",
                    "notification_message",
                )
                for field in fields:
                    if field in record:
                        setattr(task, field, record[field])

                for field in ("meeting_date", "normalized_deadline"):
                    if field in record:
                        value = record[field]
                        if isinstance(value, str) and value:
                            value = datetime.fromisoformat(
                                value.replace("Z", "+00:00")
                            )
                        setattr(task, field, value)

            return True
        except Exception as exc:
            logger.warning(
                "Could not save employee task %s: %s",
                record.get("task_id"),
                exc,
            )
            return False

    def get_employee_task(self, task_id: str) -> Optional[dict[str, Any]]:
        with self.session_scope() as session:
            task = session.get(EmployeeTask, task_id)
            return _task_to_dict(task) if task else None

    def list_employee_tasks(self) -> list[dict[str, Any]]:
        with self.session_scope() as session:
            tasks = session.scalars(
                select(EmployeeTask).order_by(EmployeeTask.created_at)
            ).all()
            return [_task_to_dict(task) for task in tasks]


_repository: Optional[MeetingRepository] = None


def get_meeting_repository() -> MeetingRepository:
    """Return the process-wide Meeting Agent repository."""
    global _repository
    if _repository is None:
        _repository = MeetingRepository()
    return _repository


# Module-level convenience wrappers used by the agent and orchestrator.
def init_db() -> None:
    get_meeting_repository().init_schema()


def save_meeting(transcript: str, analysis: dict[str, Any]) -> int:
    return get_meeting_repository().save_meeting(transcript, analysis)


def get_meeting(meeting_id: int) -> Optional[dict[str, Any]]:
    return get_meeting_repository().get_meeting(meeting_id)
