"""API routes package — exports Flask blueprints."""

from app.api.routes.health import health_bp
from app.api.routes.agents import agents_bp
from app.api.routes.tasks import tasks_bp
from app.api.routes.orchestrator import orchestrator_bp

__all__ = ["health_bp", "agents_bp", "tasks_bp", "orchestrator_bp"]
