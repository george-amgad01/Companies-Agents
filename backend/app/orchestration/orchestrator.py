"""Central orchestrator — LangGraph-powered workflow execution engine."""

from __future__ import annotations

from typing import Any, Optional
from datetime import datetime, timezone
import uuid
import time
import os

from sqlalchemy import select

from app.orchestration.state import AgentState
from app.core.logging import get_logger
from app.core.exceptions import AgentNotFoundError, ValidationError
from app.orchestration.agent_registry import get_agent_registry
from app.orchestration.graph_builder import build_graph
from app.utils.deadline_utils import normalize_deadline
from app.repositories.meeting_repository import get_meeting

from app.agents.agent_06.tools import (
    send_task_email,
    send_task_reminder_email,
)

from app.models import EmployeeTask, init_db, get_db_session

logger = get_logger(__name__)

_task_store: dict[str, dict[str, Any]] = {}


def _current_time() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _normalize_email_map(employee_emails: Any) -> dict[str, str]:
    if not isinstance(employee_emails, dict):
        return {}

    return {
        str(name).strip().casefold(): str(email).strip()
         for name, email in employee_emails.items()
        if name and isinstance(email, str) and email.strip()
    }


def _model_to_dict(task: EmployeeTask) -> dict[str, Any]:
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
            task.meeting_date.isoformat()
            if task.meeting_date else None
        ),
        "normalized_deadline": (
            task.normalized_deadline.isoformat()
            if task.normalized_deadline else None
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


class CentralOrchestrator:
    """Central orchestrator coordinating all registered agents."""

    def __init__(self) -> None:
        self._graph = build_graph()
        self._initialized = True
        self._database_available = self._initialize_database()
        logger.info("Central orchestrator initialized")

    def _initialize_database(self) -> bool:
        try:
            init_db()
            logger.info("Agent 06 database initialized")
            return True
        except Exception as exc:
            logger.warning("Database initialization failed: %s", exc)
            return False

    def _save_employee_task(self, record: dict[str, Any]) -> bool:
        try:
            with get_db_session() as session:
                task = session.get(EmployeeTask, record["task_id"])

                if task is None:
                    task = EmployeeTask(
                        task_id=record["task_id"],
                        parent_task_id=( record.get("parent_task_id") or record["task_id"]),
                        agent_id="agent_06",
                        task_type="employee_action_item",
                        title=record.get("title") or "Untitled task",
                    )
                    session.add(task)

                fields = (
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
                    "meeting_action_item_id",
                )

                for field in fields:
                    if field in record:
                        setattr(task, field, record[field])
                for field in ("meeting_date", "normalized_deadline"):
                    if field in record:
                        value = record[field]

                        if isinstance(value, str):
                            value = datetime.fromisoformat(
                                value.replace("Z", "+00:00")
                            )

                        setattr(task, field, value)

                session.commit()
                return True

        except Exception as exc:
            logger.warning(
                "Could not save employee task %s: %s",
                record.get("task_id"),
                exc,
            )
            return False

    def _load_employee_task(
        self, task_id: str
    ) -> Optional[dict[str, Any]]:
        try:
            with get_db_session() as session:
                task = session.get(EmployeeTask, task_id)
                return _model_to_dict(task) if task else None
        except Exception as exc:
            logger.warning("Could not load employee task: %s", exc)
            return None

    def _load_all_employee_tasks(self) -> list[dict[str, Any]]:
        try:
            with get_db_session() as session:
                statement = select(EmployeeTask)
                tasks = session.scalars(statement).all()
                return [_model_to_dict(task) for task in tasks]
        except Exception as exc:
            logger.warning("Could not list employee tasks: %s", exc)
            return []

    def submit_task(
        self,
        agent_id: str,
        input: Optional[dict[str, Any]] = None,
        metadata: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:

        if not agent_id:
            raise ValidationError("agent_id is required")

        registry = get_agent_registry()

        if not registry.is_registered(agent_id):
            raise AgentNotFoundError(agent_id)

        task_id = f"task_{uuid.uuid4().hex[:12]}"
        now = _current_time()

        task_record: dict[str, Any] = {
            "task_id": task_id,
            "agent_id": agent_id,
            "status": "submitted",
            "input": input or {},
            "output": None,
            "error": None,
            "metadata": metadata or {},
            "created_at": now,
            "updated_at": now,
            "history": [
                {
                    "step": "submitted",
                    "status": "submitted",
                    "at": now,
                }
            ],
            "action_tasks": [],
        }

        _task_store[task_id] = task_record

        initial_state: AgentState = {
            "task_id": task_id,
            "agent_id": agent_id,
            "input": input or {},
            "output": None,
            "status": "submitted",
            "error": None,
            "metadata": metadata or {},
            "history": [],
            "current_step": "submitted",
            "permission_checked": False,
            "registration_checked": False,
        }

   
         
        try:
            result_state = self._graph.invoke(initial_state)

            task_record["status"] = result_state.get(
                "status", "completed"
            )
            task_record["output"] = result_state.get("output")
            task_record["error"] = result_state.get("error")

            output = task_record["output"]

            if (
                agent_id == "agent_06"
                and isinstance(output, dict)
                and output.get("result") == "success"
            ):
                meeting_id = output.get("meeting_id")

                if not output.get("meeting_saved") or not meeting_id:
                    raise RuntimeError(
                        "Meeting was not saved successfully."
                    )

                meeting = get_meeting(meeting_id)

                if meeting is None:
                    raise RuntimeError(
                        "Saved meeting could not be retrieved."
                    )

                task_record["action_tasks"] = (
                    self._create_action_tasks(
                        parent_task_id=task_id,
                        analysis=meeting,
                        employee_emails=(input or {}).get(
                            "employee_emails"
                        ),
                        meeting_date=(input or {}).get(
                            "meeting_date"
                        ),
                    )
                )

        except Exception as exc:
            logger.exception(
                "Task execution failed for %s", task_id
            )
            task_record["status"] = "failed"
            task_record["error"] = str(exc)

        task_record["updated_at"] = _current_time()
        _task_store[task_id] = task_record

        return self._task_response(task_record)

           

    def _create_action_tasks(
        self,
        parent_task_id: str,
        analysis: dict[str, Any],
        employee_emails: Any,
        meeting_date: Optional[str] = None,
    ) -> list[str]:
        parsed_meeting_date = None

        if meeting_date:
            parsed_meeting_date = normalize_deadline(
                meeting_date
            )
        email_map = _normalize_email_map(employee_emails)
        action_items = analysis.get("action_items", [])

        if not isinstance(action_items, list):
            return []

        frontend_url = os.getenv(
            "FRONTEND_URL",
            "http://localhost:5173"
        ).rstrip("/")

        created_task_ids = []

        for item in action_items:
            if not isinstance(item, dict):
                continue

            action_item_id = item.get("id")

            if action_item_id is not None:
                with get_db_session() as session:

                    existing_task = session.scalar(
                        select(EmployeeTask).where(
                            EmployeeTask.meeting_action_item_id
                            == action_item_id
                        )
                    )

                    if existing_task is not None:
                        created_task_ids.append(
                            existing_task.task_id
                        )
                        continue

            normalized_deadline = normalize_deadline(
                item.get("deadline"),
                parsed_meeting_date
            )

            employee_name = item.get("employee_name")
            employee_email = None

            if isinstance(employee_name, str):
                employee_email = email_map.get(
                    employee_name.strip().casefold()
                )

            task_id = f"task_{uuid.uuid4().hex[:12]}"
            now = _current_time()
            task_url = f"{frontend_url}/#/tasks/{task_id}"

            task_record = {
                "task_id": task_id,
                "parent_task_id": parent_task_id,
                "meeting_action_item_id": item.get("id"),
                "agent_id": "agent_06",
                "task_type": "employee_action_item",
                "title": item.get("title") or "New task",
                "employee_name": employee_name,
                "employee_email": employee_email,
                "deadline": item.get("deadline"),
                "meeting_date": (
                    parsed_meeting_date.isoformat()
                    if parsed_meeting_date else None
                ),
                "normalized_deadline": (
                    normalized_deadline.isoformat()
                    if normalized_deadline else None
                ),
                "evidence": item.get("evidence"),
                "confidence": item.get("confidence"),
                "employee_status": "Unread",
                "employee_comment": None,
                 "task_url": task_url,
                "notification_status": "not_sent",
                "notification_message": None,
                "created_at": now,
                "updated_at": now,
                "employee_history": [],
            }

            # Save the task to PostgreSQL before sending any notification.
            # This prevents sending an email for a task that was not persisted.
            saved = self._save_employee_task(task_record)

            if not saved:
                logger.error(
                    "Employee task %s was not saved to PostgreSQL.",
                    task_id,
                )
                continue

            if employee_email and employee_name:
                email_result = send_task_email(
                    employee_name=employee_name,
                    employee_email=employee_email,
                    task_title=task_record["title"],
                    deadline=item.get("deadline"),
                    task_url=task_url,
                )

                task_record["notification_status"] = (
                    "sent" if email_result.get("success") else "failed"
                )
                task_record["notification_message"] = (
                    email_result.get("message")
                )
            else:
                task_record["notification_status"] = (
                    "missing_employee_email"
                )

            # Persist the final notification result as well.
            notification_saved = self._save_employee_task(task_record)
            if not notification_saved:
                logger.error(
                    "Could not save notification result for employee task %s.",
                    task_id,
                )

            _task_store[task_id] = task_record
            created_task_ids.append(task_id)

        return created_task_ids

    def get_task(
        self, task_id: str
    ) -> Optional[dict[str, Any]]:
        """Get the latest task data from PostgreSQL or memory."""

        # Check PostgreSQL first for employee action tasks.
        persisted_task = self._load_employee_task(task_id)

        if persisted_task is not None:
            _task_store[task_id] = persisted_task
            return persisted_task

        # Parent tasks are stored in memory.
        return _task_store.get(task_id)
    def update_task_status(
        self,
        task_id: str,
        new_status: str,
        comment: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:

        allowed_transitions = {
            "Unread": {"Read"},
            "Read": {"Accepted", "Rejected"},
            "Accepted": {"In Progress"},
            "In Progress": {"Completed"},
            "Completed": set(),
            "Rejected": set(),
        }

        if new_status not in allowed_transitions:
            raise ValidationError(
                f"Invalid employee task status: {new_status}"
            )

        task = self.get_task(task_id)

        if task is None:
            return None

        if task.get("task_type") != "employee_action_item":
            raise ValidationError(
                "Employee status can only be updated for action tasks."
            )

        # Validate status transition
        current_status = task["employee_status"]

        if new_status != current_status:
            if new_status not in allowed_transitions.get(
                current_status, set()
            ):
                raise ValidationError(
                    f"Cannot change status from "
                    f"{current_status} to {new_status}"
                )

        now = _current_time()

        updated_task = dict(task)
        updated_task["employee_status"] = new_status
        updated_task["employee_comment"] = comment
        updated_task["updated_at"] = now

        history = list(updated_task.get("employee_history") or [])

        history.append({
            "status": new_status,
            "comment": comment,
            "at": now,
        })

        updated_task["employee_history"] = history

        if not self._save_employee_task(updated_task):
            raise RuntimeError(
                f"Could not save employee task update: {task_id}"
            )

        _task_store[task_id] = updated_task

        return updated_task

    def send_due_task_reminders(self) -> dict[str, Any]:
        """Send one reminder for each overdue employee task."""

        now = datetime.now(timezone.utc)
        due_tasks = []
        skipped_tasks = []
        reminders_sent = 0
        reminders_failed = 0

        for task in self.list_employee_tasks():
            task_id = task.get("task_id")

            if task.get("employee_status") in {"Completed", "Rejected"}:
                continue

            deadline = task.get("deadline")

            due_at = normalize_deadline(
                task.get("normalized_deadline") or deadline
            )

            if due_at is None:
                skipped_tasks.append({
                    "task_id": task_id,
                    "reason": "unresolved_deadline",
                })
                continue

            if due_at > now:
                continue

            due_tasks.append({
                "task_id": task_id,
                "employee_name": task.get("employee_name"),
                "title": task.get("title"),
                "deadline": deadline,
                 "employee_status": task.get("employee_status"),
            })

            history = task.get("employee_history") or []

            reminder_already_sent = any(
                isinstance(entry, dict)
                and entry.get("event") == "deadline_reminder_sent"
                for entry in history
            )

            if reminder_already_sent:
                skipped_tasks.append({
                    "task_id": task_id,
                    "reason": "reminder_already_sent",
                })
                continue

            employee_name = task.get("employee_name")
            employee_email = task.get("employee_email")

            if not employee_name or not employee_email:
                skipped_tasks.append({
                    "task_id": task_id,
                    "reason": "missing_employee_name_or_email",
                })
                continue

            email_result = send_task_reminder_email(
                employee_name=employee_name,
                employee_email=employee_email,
                task_title=task.get("title") or "Untitled task",
                deadline=deadline,
                task_url=task.get("task_url"),
            )

            if email_result.get("success"):
                history.append({
                    "event": "deadline_reminder_sent",
                    "at": now.isoformat(),
                    "message": email_result.get("message"),
                })

                task["employee_history"] = history
                task["updated_at"] = now.isoformat()

                _task_store[task_id] = task
                self._save_employee_task(task)

                reminders_sent += 1

            else:
                reminders_failed += 1
                skipped_tasks.append({
                    "task_id": task_id,
                    "reason": "email_sending_failed",
                    "message": email_result.get("message"),
                })

        return {
            "checked_at": now.isoformat(),
            "due_count": len(due_tasks),
            "due_tasks": due_tasks,
            "skipped_tasks": skipped_tasks,
            "reminders_sent": reminders_sent,
            "reminders_failed": reminders_failed,
             "message": (
                f"{reminders_sent} reminder(s) sent successfully."
            ),
        }

    def list_tasks(self) -> list[dict[str, Any]]:
        employee_tasks = self._load_all_employee_tasks()

        for task in employee_tasks:
            _task_store[task["task_id"]] = task

        return list(_task_store.values())

    def list_employee_tasks(self) -> list[dict[str, Any]]:
        """Return employee tasks, preferring persisted database records."""

        database_tasks = self._load_all_employee_tasks()

        if database_tasks:
            tasks = [
                task for task in database_tasks
                if task.get("task_type") == "employee_action_item"
            ]

            for task in tasks:
                _task_store[task["task_id"]] = task

            return tasks

        return [
            task for task in _task_store.values()
            if task.get("task_type") == "employee_action_item"
        ]

    def get_employee_task_statistics(self) -> dict[str, int]:

        tasks = self.list_employee_tasks()

        statistics = {
            "total_tasks": len(tasks),
            "unread_tasks": 0,
            "read_tasks": 0,
            "accepted_tasks": 0,
            "rejected_tasks": 0,
            "in_progress_tasks": 0,
            "completed_tasks": 0,
            "pending_tasks": 0,
            "overdue_tasks": 0,
            "failed_notifications": 0,
            "unknown_deadline_tasks": 0,
        }

        status_mapping = {
            "Unread": "unread_tasks",
            "Read": "read_tasks",
            "Accepted": "accepted_tasks",
            "Rejected": "rejected_tasks",
            "In Progress": "in_progress_tasks",
            "Completed": "completed_tasks",
        }

        now = datetime.now(timezone.utc)

        for task in tasks:

            status = task.get("employee_status")

            if status in status_mapping:
                statistics[status_mapping[status]] += 1

            if task.get("notification_status") == "failed":
                statistics["failed_notifications"] += 1

            if status in {
                "Unread", "Read", "Accepted", "In Progress"
            }:

                statistics["pending_tasks"] += 1

                deadline = task.get("deadline")
                normalized = task.get("normalized_deadline")

                due_at = normalize_deadline(
                    normalized or deadline
                )

                # Debugging
                print("Task ID:", task.get("task_id"))
                print("Original deadline:", deadline)
                print("Normalized deadline:", normalized)
                print("Parsed deadline:", due_at)

                if due_at is None:
                    statistics["unknown_deadline_tasks"] += 1
                    continue

                if due_at < now:
                    statistics["overdue_tasks"] += 1

        return statistics

    def status(self) -> dict[str, Any]:
        registry = get_agent_registry()

        return {
            "initialized": self._initialized,
            "graph_compiled": self._graph is not None,
            "agents_registered": registry.agent_count(),
            "agents_ready": registry.ready_count(),
        }

    def health_check(self) -> dict[str, Any]:
        registry = get_agent_registry()
        agents = registry.list_agents()

        ready = sum(
            1 for agent in agents
            if agent.get("implementation_status") == "ready"
        )

        database_ready = self._initialize_database()

        return {
            "success": True,
            "status": "healthy",
            "orchestrator": "operational",
                        "agents_registered": registry.agent_count(),
            "agents_ready": ready,
            "kilo_gateway": "not_configured",
            "database": (
                "connected" if database_ready else "not_configured"
            ),
            "redis": "not_configured",
            "version": "1.0.0-foundation",
        }

    def _task_response(
        self, task_record: dict[str, Any]
    ) -> dict[str, Any]:

        return {
            "task_id": task_record["task_id"],
            "agent_id": task_record["agent_id"],
            "status": task_record["status"],
            "output": task_record.get("output"),
            "error": task_record.get("error"),
            "action_tasks": task_record.get("action_tasks", []),
        }


_orchestrator: Optional[CentralOrchestrator] = None


def get_orchestrator() -> CentralOrchestrator:
    global _orchestrator

    if _orchestrator is None:
        _orchestrator = CentralOrchestrator()

    return _orchestrator
