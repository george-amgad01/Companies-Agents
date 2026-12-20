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


@health_bp.get("/health/live")
def live():
    """Liveness: process is up. No external dependency is consulted."""
    return jsonify({"status": "alive", "success": True}), 200


@health_bp.get("/health/ready")
def ready():
    """Readiness: dependencies required for Agent 02 are available.

    Only booleans/aggregates are returned; no credentials, DSNs or employee
    data are exposed.
    """
    checks: dict[str, bool] = {}
    details: dict[str, object] = {}
    try:
        from app.repositories.leave_repository import get_leave_repository

        repo = get_leave_repository()
        db = repo.status()
        checks["database"] = bool(db.get("reachable"))
        checks["migrations"] = repo.migrations_applied()
        outbox = repo.outbox_stats()
        details["outbox_pending"] = outbox["pending"]
        details["worker"] = repo.worker_heartbeat()
    except Exception as exc:  # never expose internal error detail
        logger.warning("Readiness database check failed: %s", exc.__class__.__name__)
        checks["database"] = False
        checks["migrations"] = False
    try:
        from app.agents.agent_02.config import get_leave_config

        config = get_leave_config()
        checks["gateway_or_simulation"] = bool(
            config["kilo_configured"] or config["autonomy_mode"] in {"simulation", "shadow"}
        )
    except Exception:
        checks["gateway_or_simulation"] = False
    checks["auth_configured"] = bool(
        get_orchestrator() and _auth_ready()
    )
    ready_ok = all(checks.values())
    return (
        jsonify(
            {
                "success": True,
                "ready": ready_ok,
                "status": "ready" if ready_ok else "not_ready",
                "checks": checks,
                "details": details,
            }
        ),
        200 if ready_ok else 503,
    )


def _auth_ready() -> bool:
    from app.config.settings import get_settings

    settings = get_settings()
    if settings.auth.mode == "development":
        return True
    return bool(settings.auth.jwks_url or settings.auth.jwt_secret)
