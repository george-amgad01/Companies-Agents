"""Company Agent Platform Flask application factory."""

from __future__ import annotations

import os

from flask import Flask, jsonify

from app.config.settings import get_settings
from app.core.logging import configure_logging, get_logger
from app.core.exceptions import CompanyAgentError
from app.core.security import require_secret_key

logger = get_logger(__name__)


def create_app() -> Flask:
    """Create and configure the Flask application.

    Imports blueprints and initializes the orchestrator/registry inside
    the factory so that importing the `app` package alone (e.g. for agent
    unit tests) does not trigger the full route/orchestrator chain.
    """
    settings = get_settings()
    configure_logging()

    # Protected Agent 02 endpoints must never run unauthenticated in
    # production. Fail closed when verification is not configured.
    if settings.auth.mode.strip().lower() == "production":
        if not (settings.auth.jwks_url or settings.auth.jwt_secret):
            raise RuntimeError(
                "Production authentication requires AUTH_JWKS_URL or AUTH_JWT_SECRET"
            )

    app = Flask(__name__)
    # Refuse to start with the development fallback key in production.
    app.config["SECRET_KEY"] = require_secret_key()
    app.config["ENV"] = settings.flask_env
    app.config["DEBUG"] = settings.flask_debug
    app.config["MAX_CONTENT_LENGTH"] = 32 * 1024 * 1024  # 32 MB for base64 CV batches

    # Import blueprints here (after package init) to avoid circular imports.
    from app.api.routes import health as health_routes
    from app.api.routes import agents as agents_routes
    from app.api.routes import tasks as tasks_routes
    from app.api.routes import orchestrator as orchestrator_routes
    from app.api.routes import email_agent as email_agent_routes
    from app.api.routes import leave_agent as leave_agent_routes

    app.register_blueprint(health_routes.health_bp)
    app.register_blueprint(agents_routes.agents_bp)
    app.register_blueprint(tasks_routes.tasks_bp)
    app.register_blueprint(orchestrator_routes.orchestrator_bp)
    app.register_blueprint(email_agent_routes.email_agent_bp)
    app.register_blueprint(leave_agent_routes.leave_agent_bp)

    # Initialize the central orchestrator and agent registry once at startup.
    with app.app_context():
        from app.agents import load_agent_implementations
        from app.orchestration.orchestrator import get_orchestrator
        from app.orchestration.agent_registry import get_agent_registry
        from app.repositories.email_repository import get_email_repository

        # Importing agent modules is what registers them with BaseAgent.
        load_agent_implementations()
        get_orchestrator()
        get_agent_registry()

        # Create the Email Agent's tables when they are missing. A database
        # outage must not stop the platform from starting.
        try:
            get_email_repository().init_schema()
        except Exception as exc:
            logger.warning("Email Agent schema bootstrap skipped: %s", exc)

        # Create the Meeting Agent's tables when they are missing. As above,
        # a database outage must not stop the platform from starting.
        try:
            from app.repositories.meeting_repository import get_meeting_repository

            get_meeting_repository().init_schema()
        except Exception as exc:
            logger.warning("Meeting Agent schema bootstrap skipped: %s", exc)

        # Create the Leave Agent's tables when they are missing. As above, a
        # database outage must not stop the platform from starting.
        try:
            from app.repositories.leave_repository import get_leave_repository

            get_leave_repository().init_schema()
        except Exception as exc:
            logger.warning("Leave Agent schema bootstrap skipped: %s", exc)

        # Optional development-only in-memory demo data (Agent 03's store lives
        # in-process). Opt-in via DEMO_SEED_ON_START=1; never in production.
        if (
            settings.auth.mode.strip().lower() == "development"
            and os.getenv("DEMO_SEED_ON_START", "0") == "1"
        ):
            try:
                from app.demo.seed import seed_in_memory_demo_data

                seeded = seed_in_memory_demo_data()
                logger.info("In-memory demo data seeded: %s", seeded)
            except Exception as exc:
                logger.warning("In-memory demo seeding skipped: %s", exc)

        logger.info("Flask application created; orchestrator and registry initialized")

    @app.get("/")
    def root():
        return jsonify(
            {
                "success": True,
                "name": "Company Agent Platform",
                "version": "1.0.0-foundation",
                "description": "Company Automation Intelligence Platform — foundation release",
                "endpoints": {
                    "health": "/api/health",
                    "agents": "/api/agents",
                    "agent_detail": "/api/agents/<agent_id>",
                    "orchestrator_status": "/api/orchestrator/status",
                    "submit_task": "/api/tasks",
                    "task_status": "/api/tasks/<task_id>",
                    "task_history": "/api/tasks",
                    "employee_tasks": "/api/tasks/employee",
                    "task_statistics": "/api/tasks/statistics",
                    "update_task_status": "/api/tasks/<task_id>/status",
                    "run_task_reminders": "/api/tasks/reminders/run",
                },
            }
        )

    @app.errorhandler(404)
    def not_found(error):
        return jsonify(
            {
                "success": False,
                "error": "not_found",
                "message": "The requested resource was not found.",
            }
        ), 404

    @app.errorhandler(500)
    def internal_error(error):
        return jsonify(
            {
                "success": False,
                "error": "internal_error",
                "message": "An internal server error occurred.",
            }
        ), 500

    @app.errorhandler(413)
    def payload_too_large(error):
        return jsonify(
            {
                "success": False,
                "error": "payload_too_large",
                "message": "Request body exceeds the 32 MB maximum size limit.",
            }
        ), 413

    @app.errorhandler(CompanyAgentError)
    def handle_company_agent_error(error):
        return (
            jsonify(
                {
                    "success": False,
                    "error": error.code,
                    "message": error.message,
                    "details": error.details,
                }
            ),
            error.status_code,
        )

    return app
