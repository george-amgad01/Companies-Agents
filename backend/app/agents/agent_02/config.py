"""Agent 02 configuration loader.

Company-specific policy values are deliberately NOT seeded here. Runtime
autonomy mode, conflict weights, entitlements and calendars all come from
explicit configuration/database records; missing configuration fails safe.
"""

from __future__ import annotations

from typing import Any

from app.config.settings import get_settings
from app.repositories.leave_repository import get_leave_repository

# Modes in which autonomous business writes are permitted.
AUTONOMOUS_WRITE_MODES = frozenset({"limited", "controlled"})
VALID_MODES = frozenset({"simulation", "shadow", "limited", "controlled", "off"})


def get_leave_config() -> dict[str, Any]:
    settings = get_settings()
    repo = get_leave_repository()
    try:
        mode = repo.get_config("autonomy_mode", "simulation")
        kill_switch = repo.get_config("autonomy_kill_switch", "off")
    except Exception:
        # A configuration read failure must never enable autonomy.
        mode, kill_switch = "simulation", "on"
    if mode not in VALID_MODES:
        mode = "simulation"
    return {
        "autonomy_mode": mode,
        "kill_switch": kill_switch,
        "autonomous_writes_allowed": mode in AUTONOMOUS_WRITE_MODES
        and kill_switch != "on",
        "simulation": mode in {"simulation", "shadow"},
        "prompt_version": settings.leave_agent.prompt_version,
        "database_url_configured": bool(
            settings.leave_agent.database_url or settings.database.database_url
        ),
        "kilo_configured": settings.kilo_gateway.configured,
        "auth_mode": settings.auth.mode,
    }
