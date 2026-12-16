"""LangGraph workflow graph builder for the central orchestrator.

Builds a StateGraph that manages the full task lifecycle for all six
registered agent nodes.
"""

from __future__ import annotations

from typing import Any, Optional

from app.orchestration.state import AgentState
from app.core.logging import get_logger
from app.core.exceptions import AgentNotFoundError, ValidationError
from app.orchestration.agent_registry import get_agent_registry
from app.orchestration.router import (
    route_to_agent,
    validate_agent_availability,
)

# Import specialized agents so BaseAgent registers them automatically.
from app.agents.agent_06.agent import Agent06

logger = get_logger(__name__)


def _node_intake(state: AgentState) -> AgentState:
    state["status"] = "received"
    state["current_step"] = "intake"
    state["history"] = state.get("history", []) + [
        {"step": "intake", "status": "received"}
    ]
    return state


def _node_validate(state: AgentState) -> AgentState:
    agent_id = state.get("agent_id")

    if not agent_id:
        state["status"] = "failed"
        state["error"] = "agent_id is required in task input"
        state["current_step"] = "validate"
        state["history"] = state.get("history", []) + [
            {
                "step": "validate",
                "status": "failed",
                "error": "agent_id is required",
            }
        ]
        return state

    registry = get_agent_registry()

    if not registry.is_registered(agent_id):
        state["status"] = "failed"
        state["error"] = f"Agent not found: {agent_id}"
        state["current_step"] = "validate"
        state["history"] = state.get("history", []) + [
            {
                "step": "validate",
                "status": "failed",
                "error": f"agent_not_found:{agent_id}",
            }
        ]
        return state

    state["status"] = "validated"
    state["current_step"] = "validate"
    state["registration_checked"] = True
    state["history"] = state.get("history", []) + [
        {
            "step": "validate",
            "status": "validated",
            "agent_id": agent_id,
        }
    ]
    return state


def _node_check_permissions(state: AgentState) -> AgentState:
    state["permission_checked"] = True
    state["current_step"] = "check_permissions"
    state["history"] = state.get("history", []) + [
        {"step": "check_permissions", "status": "checked"}
    ]
    return state


def _node_prepare_state(state: AgentState) -> AgentState:
    state["current_step"] = "prepare_state"
    state["history"] = state.get("history", []) + [
        {"step": "prepare_state", "status": "prepared"}
    ]
    return state


def _node_dispatch(state: AgentState) -> AgentState:
    agent_id = state.get("agent_id")
    state["current_step"] = "dispatch"
    state["history"] = state.get("history", []) + [
        {
            "step": "dispatch",
            "status": "dispatched",
            "agent_id": agent_id,
        }
    ]
    return state


def _node_collect_result(state: AgentState) -> AgentState:
    state["current_step"] = "collect_result"
    state["history"] = state.get("history", []) + [
        {"step": "collect_result", "status": "collected"}
    ]
    return state


def _node_update_status(state: AgentState) -> AgentState:
    state["current_step"] = "update_status"
    state["history"] = state.get("history", []) + [
        {"step": "update_status", "status": "completed"}
    ]
    return state


def _node_error_handler(state: AgentState) -> AgentState:
    state["status"] = "failed"
    state["current_step"] = "error_handler"
    state["history"] = state.get("history", []) + [
        {
            "step": "error_handler",
            "status": "failed",
            "error": state.get("error"),
        }
    ]
    return state


def _node_placeholder_agent(state: AgentState) -> AgentState:
    agent_id = state.get("agent_id", "unknown")

    state["status"] = "pending_configuration"
    state["output"] = {
        "agent_id": agent_id,
        "result": "pending_configuration",
        "message": (
            "Agent is registered but its implementation "
            "or required configuration is not ready."
        ),
        "implemented": False,
    }
    state["error"] = None
    state["current_step"] = "placeholder_agent"
    state["history"] = state.get("history", []) + [
        {
            "step": "placeholder_agent",
            "status": "pending_configuration",
            "agent_id": agent_id,
        }
    ]
    return state


def _make_agent_node(agent_id: str):

    def agent_node(state: AgentState) -> AgentState:
        selected_agent_id = state.get("agent_id")

        try:
            from app.agents.base.base_agent import BaseAgent

            agent_cls = BaseAgent.get_registered(selected_agent_id)

            if agent_cls is not None:

                if getattr(
                    agent_cls,
                    "implementation_status",
                    "pending_configuration",
                ) != "ready":

                    state["status"] = "pending_configuration"
                    state["current_step"] = f"agent_{selected_agent_id}"
                    state["history"] = state.get("history", []) + [
                        {
                            "step": f"agent_{selected_agent_id}",
                            "status": "pending_configuration",
                            "agent_id": selected_agent_id,
                        }
                    ]
                    return state

                agent = agent_cls()
                result = agent.execute(state.get("input", {}))

                state["output"] = result

                if result.get("result") in (
                    "error",
                    "not_configured",
                    "pending_configuration",
                ):
                    state["status"] = (
                        "pending_configuration"
                        if result.get("result") in (
                            "not_configured",
                            "pending_configuration",
                        )
                        else "failed"
                    )
                else:
                    state["status"] = "completed"

                state["current_step"] = f"agent_{selected_agent_id}"
                state["history"] = state.get("history", []) + [
                    {
                        "step": f"agent_{selected_agent_id}",
                        "status": state["status"],
                        "agent_id": selected_agent_id,
                    }
                ]

                return state

        except Exception as exc:
            logger.exception(
                "Agent %s execution failed",
                selected_agent_id,
            )
            state["error"] = str(exc)
            state["status"] = "failed"
            return state

        state["status"] = "pending_configuration"
        state["current_step"] = f"agent_{selected_agent_id}"
        state["history"] = state.get("history", []) + [
            {
                "step": f"agent_{selected_agent_id}",
                "status": "pending_configuration",
                "agent_id": selected_agent_id,
            }
        ]
        return state

    return agent_node


def _agent_result_router(state: AgentState) -> str:
    if state.get("status") == "failed":
        return "error_handler"

    if state.get("status") == "pending_configuration":
        return "placeholder_agent"

    return "collect_result"


def build_graph():
    """Build and compile the LangGraph workflow."""

    try:
        from langgraph.graph import StateGraph, END

        workflow = StateGraph(AgentState)

        workflow.add_node("intake", _node_intake)
        workflow.add_node("validate", _node_validate)
        workflow.add_node(
            "check_permissions",
            _node_check_permissions,
        )
        workflow.add_node("prepare_state", _node_prepare_state)
        workflow.add_node("dispatch", _node_dispatch)
        workflow.add_node("collect_result", _node_collect_result)
        workflow.add_node("update_status", _node_update_status)
        workflow.add_node("error_handler", _node_error_handler)
        workflow.add_node(
            "placeholder_agent",
            _node_placeholder_agent,
        )

        registry = get_agent_registry()

        for registered_id in registry.get_agent_ids():
            workflow.add_node(
                f"agent_{registered_id}",
                _make_agent_node(registered_id),
            )

        workflow.set_entry_point("intake")

        workflow.add_edge("intake", "validate")
        workflow.add_edge("validate", "check_permissions")
        workflow.add_edge(
            "check_permissions",
            "prepare_state",
        )
        workflow.add_edge("prepare_state", "dispatch")

        workflow.add_conditional_edges(
            "dispatch",
            route_to_agent,
        )

        for registered_id in registry.get_agent_ids():
            workflow.add_conditional_edges(
                f"agent_{registered_id}",
                _agent_result_router,
                {
                    "collect_result": "collect_result",
                    "error_handler": "error_handler",
                    "placeholder_agent": "placeholder_agent",
                },
            )

        workflow.add_edge("collect_result", "update_status")
        workflow.add_edge("update_status", END)
        workflow.add_edge("error_handler", END)
        workflow.add_edge("placeholder_agent", "collect_result")

        return workflow.compile()

    except ImportError:
        logger.warning(
            "LangGraph not installed; using fallback executor"
        )
        return _FallbackGraph()


class _FallbackGraph:
    """Lightweight synchronous fallback when LangGraph is unavailable."""

    def __init__(self) -> None:
        self.compiled = True

    def invoke(self, state: dict[str, Any]) -> dict[str, Any]:

        agent_id = state.get("agent_id")

        if not agent_id:
            state["status"] = "failed"
            state["error"] = "agent_id is required"
            return state

        registry = get_agent_registry()

        if not registry.is_registered(agent_id):
            state["status"] = "failed"
            state["error"] = f"Agent not registered: {agent_id}"
            return state

        try:
            from app.agents.base.base_agent import BaseAgent

            agent_cls = BaseAgent.get_registered(agent_id)

            if agent_cls is not None:
                if getattr(
                    agent_cls,
                    "implementation_status",
                    "pending_configuration",
                ) == "ready":
                    result = agent_cls().execute(
                        state.get("input", {})
                    )
                    state["output"] = result
                    state["status"] = "completed"
                    return state

        except Exception as exc:
            logger.exception("Fallback agent execution failed")
            state["status"] = "failed"
            state["error"] = str(exc)
            return state

        state["status"] = "pending_configuration"
        state["output"] = {
            "agent_id": agent_id,
            "result": "pending_configuration",
            "message": "Agent registered; awaiting configuration.",
            "implemented": False,
        }
        return state