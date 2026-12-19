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
import sys
from typing import Dict

from app.agents.base.base_agent import BaseAgent

logger = logging.getLogger(__name__)

AGENT_MODULES: tuple[str, ...] = tuple(
    f"app.agents.agent_{index:02d}.agent" for index in range(1, 7)
)

_loaded: Dict[str, str] = {}


def _agent_id_from_module(module_name: str) -> str:
    """Map ``app.agents.agent_03.agent`` to ``agent_03``."""
    return module_name.split(".")[2]


def load_agent_implementations(force: bool = False) -> Dict[str, str]:
    """Import every agent implementation module (idempotent and self-healing).

    Import caching alone is not enough: a module may already be in
    ``sys.modules`` while its ``BaseAgent`` subclass is no longer registered
    (for example after a registry reset in tests). Verify registration on
    every call and re-execute only the *missing* modules so dispatch never
    silently falls back to an unimplemented placeholder.

    A module whose class is already registered is never reloaded. Reloading an
    already-imported module re-executes its class definition and replaces the
    registered class object with a new one, which breaks object identity for
    any code holding a reference to the original class (and makes behaviour
    depend on test/import order). Only ``force=True`` re-executes every module.
    """
    if force:
        targets = list(AGENT_MODULES)
    else:
        targets = [
            module_name
            for module_name in AGENT_MODULES
            if BaseAgent.get_registered(_agent_id_from_module(module_name)) is None
        ]
        # Keep the informational status map complete even when nothing needs
        # (re)importing: every slot is accounted for as registered.
        for module_name in AGENT_MODULES:
            if module_name not in targets:
                _loaded[module_name] = "registered"

    if not targets:
        return dict(_loaded)

    for module_name in targets:
        try:
            existing = sys.modules.get(module_name)
            if existing is not None:
                importlib.reload(existing)
            else:
                importlib.import_module(module_name)
            _loaded[module_name] = "imported"
        except Exception as exc:  # a broken agent must not take the app down
            _loaded[module_name] = f"error: {exc.__class__.__name__}: {exc}"
            logger.warning("Could not import agent module %s: %s", module_name, exc)
    return dict(_loaded)
