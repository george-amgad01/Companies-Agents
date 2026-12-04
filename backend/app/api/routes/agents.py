"""Agent API routes."""

from __future__ import annotations

from flask import Blueprint, jsonify

from app.core.logging import get_logger
from app.orchestration.agent_registry import get_agent_registry

logger = get_logger(__name__)

agents_bp = Blueprint("agents", __name__, url_prefix="/api")


@agents_bp.get("/agents")
def list_agents():
    try:
        registry = get_agent_registry()
        agents = registry.list_agents()
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to list agents")
        return (
            jsonify(
                {
                    "success": False,
                    "error": "list_agents_failed",
                    "message": str(exc),
                    "agents": [],
                }
            ),
            500,
        )
    return jsonify({"success": True, "agents": agents, "count": len(agents)}), 200


@agents_bp.get("/agents/<agent_id>")
def get_agent(agent_id: str):
    try:
        registry = get_agent_registry()
        agent = registry.get_agent(agent_id)
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception("Failed to get agent %s", agent_id)
        return (
            jsonify(
                {
                    "success": False,
                    "error": "get_agent_failed",
                    "message": str(exc),
                    "agent_id": agent_id,
                }
            ),
            500,
        )
    if agent is None:
        return (
            jsonify(
                {
                    "success": False,
                    "error": "agent_not_found",
                    "message": f"Agent not found: {agent_id}",
                    "agent_id": agent_id,
                }
            ),
            404,
        )
    return jsonify({"success": True, "agent": agent}), 200
