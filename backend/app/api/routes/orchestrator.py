"""Orchestrator API routes."""

from __future__ import annotations

from flask import Blueprint, jsonify

from app.core.logging import get_logger
from app.orchestration.orchestrator import get_orchestrator

logger = get_logger(__name__)

orchestrator_bp = Blueprint("orchestrator", __name__, url_prefix="/api")


@orchestrator_bp.get("/orchestrator/status")
def orchestrator_status():
    try:
        orchestrator = get_orchestrator()
        status = orchestrator.status()
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to get orchestrator status")
        return (
            jsonify(
                {
                    "success": False,
                    "error": "orchestrator_status_failed",
                    "message": str(exc),
                    "status": "error",
                }
            ),
            500,
        )
    return jsonify({"success": True, "orchestrator": status}), 200
