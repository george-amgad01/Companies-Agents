"""Task API routes."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from app.api.schemas.task import TaskSubmitRequest
from app.core.logging import get_logger
from app.orchestration.orchestrator import get_orchestrator
from app.core.exceptions import ValidationError, CompanyAgentError

logger = get_logger(__name__)

tasks_bp = Blueprint("tasks", __name__, url_prefix="/api")


@tasks_bp.post("/tasks")
def submit_task():
    data = request.get_json(silent=True) or {}
    try:
        request_schema = TaskSubmitRequest(**data)
    except Exception as exc:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "validation_error",
                    "message": "Invalid task submission",
                    "details": str(exc),
                }
            ),
            400,
        )

    # Protected agents require a verified platform principal. Agent 02 must
    # never receive actor identity from the request body. Other agents keep
    # their existing open behaviour for backwards compatibility.
    execution_context = None
    if request_schema.agent_id == "agent_02":
        from app.core.auth import get_principal

        principal = get_principal(request.headers, required=True)
        execution_context = principal.to_context()

    try:
        orchestrator = get_orchestrator()
        result = orchestrator.submit_task(
            agent_id=request_schema.agent_id,
            input=request_schema.input,
            metadata=request_schema.metadata,
            context=execution_context,
        )
        return (
            jsonify(
                {
                    "success": True,
                    "task_id": result["task_id"],
                    "agent_id": result["agent_id"],
                    "status": result["status"],
                    "output": result.get("output"),
                    "error": result.get("error"),
                    "action_tasks": result.get("action_tasks", []),
                }
            ),
            202,
        )
    except ValidationError as exc:
        return (
            jsonify(
                {
                    "success": False,
                    "error": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            ),
            exc.status_code,
        )
    except CompanyAgentError as exc:
        return (
            jsonify(
                {
                    "success": False,
                    "error": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            ),
            exc.status_code,
        )
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to submit task")
        return (
            jsonify(
                {
                    "success": False,
                    "error": "task_submission_failed",
                    "message": str(exc),
                }
            ),
            500,
        )


@tasks_bp.get("/tasks/<task_id>")
def get_task(task_id: str):
    try:
        orchestrator = get_orchestrator()
        result = orchestrator.get_task(task_id)
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to get task %s", task_id)
        return (
            jsonify(
                {
                    "success": False,
                    "error": "get_task_failed",
                    "message": str(exc),
                    "task_id": task_id,
                }
            ),
            500,
        )
    if result is None:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "task_not_found",
                    "message": f"Task not found: {task_id}",
                    "task_id": task_id,
                }
            ),
            404,
        )
    return jsonify({"success": True, "task": result}), 200


@tasks_bp.get("/tasks")
def list_tasks():
    try:
        orchestrator = get_orchestrator()
        tasks = orchestrator.list_tasks()
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to list tasks")
        return (
            jsonify(
                {
                    "success": False,
                    "error": "list_tasks_failed",
                    "message": str(exc),
                    "tasks": [],
                }
            ),
            500,
        )
    return jsonify({"success": True, "tasks": tasks, "count": len(tasks)}), 200


@tasks_bp.get("/tasks/employee")
def list_employee_tasks():
    """Return only individual employee action tasks."""
    try:
        orchestrator = get_orchestrator()
        tasks = orchestrator.list_employee_tasks()
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to list employee tasks")
        return (
            jsonify(
                {
                    "success": False,
                    "error": "list_employee_tasks_failed",
                    "message": str(exc),
                    "tasks": [],
                }
            ),
            500,
        )
    return jsonify({"success": True, "tasks": tasks, "count": len(tasks)}), 200


@tasks_bp.get("/tasks/statistics")
def get_task_statistics():
    """Return employee task statistics for the admin dashboard."""
    try:
        orchestrator = get_orchestrator()
        statistics = orchestrator.get_employee_task_statistics()
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to get task statistics")
        return (
            jsonify(
                {
                    "success": False,
                    "error": "task_statistics_failed",
                    "message": str(exc),
                }
            ),
            500,
        )
    return jsonify({"success": True, "statistics": statistics}), 200


@tasks_bp.patch("/tasks/<task_id>/status")
def update_task_status(task_id: str):
    """Update an employee task's status and optional comment."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return (
            jsonify(
                {
                    "success": False,
                    "error": "validation_error",
                    "message": "A JSON object is required.",
                }
            ),
            400,
        )

    new_status = data.get("status")
    comment = data.get("comment")
    allowed_statuses = {
        "Read",
        "Accepted",
        "Rejected",
        "In Progress",
        "Completed",
    }
    if new_status not in allowed_statuses:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "invalid_status",
                    "message": "Invalid employee task status.",
                    "allowed_statuses": sorted(allowed_statuses),
                }
            ),
            400,
        )
    if comment is not None and not isinstance(comment, str):
        return (
            jsonify(
                {
                    "success": False,
                    "error": "invalid_comment",
                    "message": "Comment must be a string.",
                }
            ),
            400,
        )

    try:
        orchestrator = get_orchestrator()
        result = orchestrator.update_task_status(
            task_id=task_id, new_status=new_status, comment=comment
        )
        if result is None:
            return (
                jsonify(
                    {
                        "success": False,
                        "error": "task_not_found",
                        "message": f"Task not found: {task_id}",
                    }
                ),
                404,
            )
        return (
            jsonify(
                {
                    "success": True,
                    "message": "Task status updated successfully.",
                    "task": result,
                }
            ),
            200,
        )
    except ValidationError as exc:
        return (
            jsonify(
                {
                    "success": False,
                    "error": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            ),
            exc.status_code,
        )
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to update task status: %s", task_id)
        return (
            jsonify(
                {
                    "success": False,
                    "error": "task_status_update_failed",
                    "message": str(exc),
                }
            ),
            500,
        )


@tasks_bp.post("/tasks/reminders/run")
def run_task_reminders():
    """Run the employee task reminder check."""
    try:
        orchestrator = get_orchestrator()
        result = orchestrator.send_due_task_reminders()
        return (
            jsonify(
                {
                    "success": True,
                    "message": "Task reminder check completed.",
                    "reminders": result,
                }
            ),
            200,
        )
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to run task reminders")
        return (
            jsonify(
                {
                    "success": False,
                    "error": "reminder_execution_failed",
                    "message": str(exc),
                }
            ),
            500,
        )
