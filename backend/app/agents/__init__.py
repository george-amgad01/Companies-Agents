"""Agents package.

Agent classes register themselves in ``BaseAgent._REGISTERED_AGENTS`` when
their module is imported, so the orchestrator needs a single explicit import
step. ``load_agent_implementations()`` is called from the Flask factory and
from the orchestrator constructor; importing an agent module is what makes it
dispatchable.
"""

from __future__ import annotations

import importlib
import logging
from typing import Dict

logger = logging.getLogger(__name__)

AGENT_MODULES: tuple[str, ...] = tuple(
    f"app.agents.agent_{index:02d}.agent" for index in range(1, 7)
)

_loaded: Dict[str, str] = {}


def load_agent_implementations(force: bool = False) -> Dict[str, str]:
    """Import every agent implementation module (idempotent)."""
    if _loaded and not force:
        return dict(_loaded)
    for module_name in AGENT_MODULES:
        try:
            importlib.import_module(module_name)
            _loaded[module_name] = "imported"
        except Exception as exc:  # a broken agent must not take the app down
            _loaded[module_name] = f"error: {exc.__class__.__name__}: {exc}"
            logger.warning("Could not import agent module %s: %s", module_name, exc)
    return dict(_loaded)
