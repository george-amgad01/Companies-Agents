"""Agent 06 tool definitions — placeholder.

No tools are defined until the project owner supplies the agent
specification. Tools must be declared here and wired through the
shared BaseAgent contract / orchestrator dispatch interface.
"""

from __future__ import annotations

from typing import Any, Dict, List


TOOLS: List[Dict[str, Any]] = []


def list_tools() -> List[Dict[str, Any]]:
    return list(TOOLS)

