"""Central orchestrator — LangGraph-powered workflow execution engine."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
import os
import uuid
import time

from app.orchestration.state import AgentState
from app.core.logging import get_logger
from app.core.exceptions import AgentNotFoundError, AgentNotReadyError, ValidationError
from app.orchestration.agent_registry import get_agent_registry
from app.orchestration.graph_builder import build_graph
from app.utils.deadline_utils import normalize_deadline
from app.repositories.meeting_repository import (
    get_meeting,
    get_meeting_repository,
    init_db,
)
from app.agents.agent_06.tools import send_task_email, send_task_reminder_email

logger = get_logger(__name__)

# In-memory task store (parent tasks; employee action tasks are persisted).
_task_store: dict[str, dict[str, Any]] = {}

# Mapping from agent_id to keys whose values must be redacted before storing
# task records, metadata, or history. Kept per-agent so redacting a key for
# one agent (e.g. "message" for agent_03) never hides inputs of other agents.
SENSITIVE_INPUT_KEYS_BY_AGENT: dict[str, frozenset[str]] = {
    "agent_03": frozenset(
        {"message", "customer_name", "customer_contact", "subject", "attachments"}
    ),
    "agent_04": frozenset({"cv_text", "cv_file_base64"}),
    "agent_02": frozenset(
        {"message", "employee_email", "medical_flag", "document_ref", "reason"}
    ),
}


def _redact_sensitive_fields(
    value: Any, sensitive_keys: frozenset[str] = frozenset()
) -> Any:
    """Recursively replace sensitive key values with a short length placeholder."""
    if not sensitive_keys:
        return value
    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            if key in sensitive_keys:
                redacted[key] = (
                    f"[redacted: {len(item)} chars]"
                    if isinstance(item, str)
                    else "[redacted]"
                )
            else:
                redacted[key] = _redact_sensitive_fields(item, sensitive_keys)
        return redacted
    if isinstance(value, list):
        return [_redact_sensitive_fields(item, sensitive_keys) for item in value]
    return value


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


class CentralOrchestrator:
    """Central orchestrator coordinating all six registered agents.

    Responsibilities:
      - Receive and validate tasks.
      - Route to the correct agent via LangGraph.
      - Track task status and history.
      - Turn Meeting Agent analyses into persisted employee action tasks,
        notifications, reminders and status transitions.
      - Expose health and status for the frontend and operators.
    """

    def __init__(self) -> None:
        # Import agent modules first so BaseAgent registration happens before
        # the graph binds each agent slot to its implementation.
        from app.agents import load_agent_implementations

        load_agent_implementations()
        self._graph = build_graph()
        self._initialized = True
        self._database_available = self._initialize_database()
        logger.info("Central orchestrator initialized")

    def _initialize_database(self) -> bool:
        """Create Meeting Agent tables; a DB outage must not stop the app."""
        try:
            init_db()
            return True
        except Exception as exc:
            logger.warning("Meeting Agent schema bootstrap skipped: %s", exc)
            return False

    # -- employee task persistence ------------------------------------------
    def _save_employee_task(self, record: dict[str, Any]) -> bool:
        return get_meeting_repository().save_employee_task(record)

    def _load_employee_task(self, task_id: str) -> Optional[dict[str, Any]]:
        try:
            return get_meeting_repository().get_employee_task(task_id)
        except Exception as exc:
            logger.warning("Could not load employee task %s: %s", task_id, exc)
            return None

    def _load_all_employee_tasks(self) -> list[dict[str, Any]]:
        try:
            return get_meeting_repository().list_employee_tasks()
        except Exception as exc:
            logger.warning("Could not list employee tasks: %s", exc)
            return []

    def submit_task(
        self,
        agent_id: str,
        input: Optional[dict[str, Any]] = None,
        metadata: Optional[dict[str, Any]] = None,
        context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Submit a task for execution by the target agent.

        ``context`` is platform-supplied (authenticated principal, conversation
        and request IDs). It is never a substitute for authorization and is
        merged with metadata before being passed to ``execute_with_context``.
        """
        if not agent_id:
            raise ValidationError("agent_id is required")

        registry = get_agent_registry()
        if not registry.is_registered(agent_id):
            raise AgentNotFoundError(agent_id)

        agent = registry.get_agent(agent_id)
        impl_status = agent.get("implementation_status", "pending_configuration")
        if impl_status != "ready":
            # Still allow submission; the orchestrator will return
            # pending_configuration truthfully rather than fabricating
            # a result.
            pass

        task_id = f"task_{uuid.uuid4().hex[:12]}"
        now = _current_time()

        raw_input = input or {}
        raw_metadata = metadata or {}
        sensitive_keys = SENSITIVE_INPUT_KEYS_BY_AGENT.get(agent_id, frozenset())

        task_record: dict[str, Any] = {
            "task_id": task_id,
            "agent_id": agent_id,
            "status": "submitted",
            "input": _redact_sensitive_fields(raw_input, sensitive_keys),
            "output": None,
            "error": None,
            "metadata": _redact_sensitive_fields(raw_metadata, sensitive_keys),
            "created_at": now,
            "updated_at": now,
            "history": [{"step": "submitted", "status": "submitted", "at": now}],
            "action_tasks": [],
        }
        _task_store[task_id] = task_record

        # Execute through the LangGraph graph with the full unredacted input.
        # Platform-owned context: metadata first, explicit authenticated
        # context second so a verified principal cannot be overridden by a
        # client-supplied metadata field.
        execution_context: dict[str, Any] = dict(raw_metadata)
        if context:
            execution_context.update(context)
        execution_context.setdefault("task_id", task_id)
        execution_context.setdefault("agent_id", agent_id)

        initial_state: AgentState = {
            "task_id": task_id,
            "agent_id": agent_id,
            "input": raw_input,
            "output": None,
            "status": "submitted",
            "error": None,
            "metadata": raw_metadata,
            "context": execution_context,
            "history": [],
            "current_step": "submitted",
            "permission_checked": False,
            "registration_checked": False,
        }

        try:
            result_state = self._graph.invoke(initial_state)  # type: ignore[attr-defined]
            task_record["status"] = result_state.get("status", "completed")
            task_record["output"] = result_state.get("output")
            task_record["error"] = result_state.get("error")
            task_record["history"] = _redact_sensitive_fields(
                result_state.get("history", task_record["history"]), sensitive_keys
            )

            output = task_record["output"]
            if (
                agent_id == "agent_06"
                and isinstance(output, dict)
                and output.get("result") == "success"
            ):
                meeting_id = output.get("meeting_id")
                if not output.get("meeting_saved") or not meeting_id:
                    raise RuntimeError("Meeting was not saved successfully.")

                meeting = get_meeting(meeting_id)
                if meeting is None:
                    raise RuntimeError("Saved meeting could not be retrieved.")

                task_record["action_tasks"] = self._create_action_tasks(
                    parent_task_id=task_id,
                    analysis=meeting,
                    employee_emails=raw_input.get("employee_emails"),
                    meeting_date=raw_input.get("meeting_date"),
                )
        except Exception as exc:
            logger.exception("Task execution failed for %s", task_id)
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
        """Create one persisted employee task per meeting action item."""
        parsed_meeting_date = normalize_deadline(meeting_date) if meeting_date else None
        email_map = _normalize_email_map(employee_emails)
        action_items = analysis.get("action_items", [])
        if not isinstance(action_items, list):
            return []

        frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
        created_task_ids: list[str] = []

        for item in action_items:
            if not isinstance(item, dict):
                continue

            action_item_id = item.get("id")
            if action_item_id is not None:
                existing = next(
                    (
                        task
                        for task in self._load_all_employee_tasks()
                        if task.get("meeting_action_item_id") == action_item_id
                    ),
                    None,
                )
                if existing is not None:
                    created_task_ids.append(existing["task_id"])
                    continue

            normalized_deadline = normalize_deadline(
                item.get("deadline"), parsed_meeting_date
            )
            employee_name = item.get("employee_name")
            employee_email = (
                email_map.get(employee_name.strip().casefold())
                if isinstance(employee_name, str)
                else None
            )

            task_id = f"task_{uuid.uuid4().hex[:12]}"
            now = _current_time()
            task_url = f"{frontend_url}/#/tasks/{task_id}"

            task_record: dict[str, Any] = {
                "task_id": task_id,
                "parent_task_id": parent_task_id,
                "meeting_action_item_id": action_item_id,
                "agent_id": "agent_06",
                "task_type": "employee_action_item",
                "title": item.get("title") or "New task",
                "employee_name": employee_name,
                "employee_email": employee_email,
                "deadline": item.get("deadline"),
                "meeting_date": (
                    parsed_meeting_date.isoformat() if parsed_meeting_date else None
                ),
                "normalized_deadline": (
                    normalized_deadline.isoformat() if normalized_deadline else None
                ),
                "evidence": item.get("evidence"),
                "confidence": item.get("confidence"),
                "employee_status": "Unread",
                "employee_comment": None,
                "employee_history": [],
                "task_url": task_url,
                "notification_status": "not_sent",
                "notification_message": None,
                "created_at": now,
                "updated_at": now,
            }

            # Persist before notifying: never email about an unsaved task.
            if not self._save_employee_task(task_record):
                logger.error(
                    "Employee task %s was not saved; notification skipped.", task_id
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
                task_record["notification_message"] = email_result.get("message")
            else:
                task_record["notification_status"] = "missing_employee_email"

            if not self._save_employee_task(task_record):
                logger.error(
                    "Could not save notification result for employee task %s.",
                    task_id,
                )

            _task_store[task_id] = task_record
            created_task_ids.append(task_id)

        return created_task_ids

    def get_task(self, task_id: str) -> Optional[dict[str, Any]]:
        """Get employee action tasks from persistence, parent tasks from memory."""
        persisted_task = self._load_employee_task(task_id)
        if persisted_task is not None:
            _task_store[task_id] = persisted_task
            return persisted_task
        return _task_store.get(task_id)

    def list_tasks(self) -> list[dict[str, Any]]:
        for task in self._load_all_employee_tasks():
            _task_store[task["task_id"]] = task
        return list(_task_store.values())

    def list_employee_tasks(self) -> list[dict[str, Any]]:
        """Return employee tasks, preferring persisted database records."""
        database_tasks = self._load_all_employee_tasks()
        if database_tasks:
            tasks = [
                task
                for task in database_tasks
                if task.get("task_type") == "employee_action_item"
            ]
            for task in tasks:
                _task_store[task["task_id"]] = task
            return tasks
        return [
            task
            for task in _task_store.values()
            if task.get("task_type") == "employee_action_item"
        ]

    def update_task_status(
        self,
        task_id: str,
        new_status: str,
        comment: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        """Apply a validated employee task status transition."""
        allowed_transitions = {
            "Unread": {"Read"},
            "Read": {"Accepted", "Rejected"},
            "Accepted": {"In Progress"},
            "In Progress": {"Completed"},
            "Completed": set(),
            "Rejected": set(),
        }
        if new_status not in allowed_transitions:
            raise ValidationError(f"Invalid employee task status: {new_status}")

        task = self.get_task(task_id)
        if task is None:
            return None
        if task.get("task_type") != "employee_action_item":
            raise ValidationError(
                "Employee status can only be updated for action tasks."
            )

        current_status = task.get("employee_status")
        if new_status != current_status:
            if new_status not in allowed_transitions.get(current_status, set()):
                raise ValidationError(
                    f"Cannot change status from {current_status} to {new_status}"
                )

        now = _current_time()
        updated_task = dict(task)
        updated_task["employee_status"] = new_status
        updated_task["employee_comment"] = comment
        updated_task["updated_at"] = now

        history = list(updated_task.get("employee_history") or [])
        history.append({"status": new_status, "comment": comment, "at": now})
        updated_task["employee_history"] = history

        if not self._save_employee_task(updated_task):
            raise RuntimeError(f"Could not save employee task update: {task_id}")

        _task_store[task_id] = updated_task
        return updated_task

    def send_due_task_reminders(self) -> dict[str, Any]:
        """Send at most one reminder for each overdue employee task."""
        now = datetime.now(timezone.utc)
        due_tasks: list[dict[str, Any]] = []
        skipped_tasks: list[dict[str, Any]] = []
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
                skipped_tasks.append(
                    {"task_id": task_id, "reason": "unresolved_deadline"}
                )
                continue
            if due_at > now:
                continue

            due_tasks.append(
                {
                    "task_id": task_id,
                    "employee_name": task.get("employee_name"),
                    "title": task.get("title"),
                    "deadline": deadline,
                    "employee_status": task.get("employee_status"),
                }
            )

            history = list(task.get("employee_history") or [])
            if any(
                isinstance(entry, dict)
                and entry.get("event") == "deadline_reminder_sent"
                for entry in history
            ):
                skipped_tasks.append(
                    {"task_id": task_id, "reason": "reminder_already_sent"}
                )
                continue

            employee_name = task.get("employee_name")
            employee_email = task.get("employee_email")
            if not employee_name or not employee_email:
                skipped_tasks.append(
                    {
                        "task_id": task_id,
                        "reason": "missing_employee_name_or_email",
                    }
                )
                continue

            email_result = send_task_reminder_email(
                employee_name=employee_name,
                employee_email=employee_email,
                task_title=task.get("title") or "Untitled task",
                deadline=deadline,
                task_url=task.get("task_url"),
            )
            if email_result.get("success"):
                history.append(
                    {
                        "event": "deadline_reminder_sent",
                        "at": now.isoformat(),
                        "message": email_result.get("message"),
                    }
                )
                task["employee_history"] = history
                task["updated_at"] = now.isoformat()
                _task_store[task_id] = task
                self._save_employee_task(task)
                reminders_sent += 1
            else:
                reminders_failed += 1
                skipped_tasks.append(
                    {
                        "task_id": task_id,
                        "reason": "email_sending_failed",
                        "message": email_result.get("message"),
                    }
                )

        return {
            "checked_at": now.isoformat(),
            "due_count": len(due_tasks),
            "due_tasks": due_tasks,
            "skipped_tasks": skipped_tasks,
            "reminders_sent": reminders_sent,
            "reminders_failed": reminders_failed,
            "message": f"{reminders_sent} reminder(s) sent successfully.",
        }

    def get_employee_task_statistics(self) -> dict[str, int]:
        """Return employee task statistics for the admin dashboard."""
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
            if status in {"Unread", "Read", "Accepted", "In Progress"}:
                statistics["pending_tasks"] += 1
                due_at = normalize_deadline(
                    task.get("normalized_deadline") or task.get("deadline")
                )
                if due_at is None:
                    statistics["unknown_deadline_tasks"] += 1
                elif due_at < now:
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
        ready = sum(1 for a in agents if a.get("implementation_status") == "ready")
        kilo_status = "not_configured"
        try:
            from app.integrations.kilo_gateway import get_kilo_client

            kilo_status = (
                "configured" if get_kilo_client().is_configured() else "not_configured"
            )
        except Exception:  # pragma: no cover - defensive
            kilo_status = "error"

        database_status = "not_configured"
        try:
            from app.repositories.email_repository import get_email_repository

            database = get_email_repository().status()
            if database.get("reachable"):
                database_status = f"{database['dialect']}:ready"
        except Exception:  # pragma: no cover - defensive
            database_status = "error"

        return {
            "success": True,
            "status": "healthy",
            "orchestrator": "operational",
            "agents_registered": registry.agent_count(),
            "agents_ready": ready,
            "kilo_gateway": kilo_status,
            "database": database_status,
            "redis": "not_configured",
            "version": "1.0.0-foundation",
        }

    def _task_response(self, task_record: dict[str, Any]) -> dict[str, Any]:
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
