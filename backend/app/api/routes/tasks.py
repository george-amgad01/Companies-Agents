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

    try:
        orchestrator = get_orchestrator()
        result = orchestrator.submit_task(
            agent_id=request_schema.agent_id,
            input=request_schema.input,
            metadata=request_schema.metadata,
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
