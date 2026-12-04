"""Health API routes."""

from __future__ import annotations

from flask import Blueprint, jsonify

from app.core.logging import get_logger
from app.orchestration.orchestrator import get_orchestrator

logger = get_logger(__name__)

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health():
    try:
        orchestrator = get_orchestrator()
        health = orchestrator.health_check()
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Health check failed")
        return (
            jsonify(
                {
                    "success": False,
                    "error": "health_check_failed",
                    "message": str(exc),
                    "status": "unhealthy",
                    "orchestrator": "error",
                    "agents_registered": 0,
                    "agents_ready": 0,
                    "kilo_gateway": "not_configured",
                    "database": "not_configured",
                    "redis": "not_configured",
                    "version": "1.0.0-foundation",
                }
            ),
            500,
        )
    return jsonify(health), 200
