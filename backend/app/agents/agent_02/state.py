"""Agent 02 internal state.

It inherits the platform's shared ``AgentState`` rather than redefining those
fields. Domain fields are private to Agent 02 and are never written back into
the shared orchestrator state except through the final structured output.
"""

from __future__ import annotations

from typing import Any, Optional

from app.orchestration.state import AgentState
from typing_extensions import TypedDict


class LeaveAgentState(AgentState, total=False):
    action: str
    conversation_id: str
    request_id: str
    actor: dict[str, Any]
    draft_request: dict[str, Any]
    validated_request: dict[str, Any]
    missing_fields: list[str]
    policy_version_id: Optional[str]
    calendar_result: dict[str, Any]
    balance_snapshot: dict[str, Any]
    coverage_snapshot: dict[str, Any]
    conflict_group_id: Optional[str]
    feasible_candidates: list[dict[str, Any]]
    selected_candidate_id: Optional[str]
    decision_level: str
    decision_reason: str
    decision_record: dict[str, Any]
    execution_result: dict[str, Any]
    audit_event_ids: list[str]
    response_message: str
    needs_human_review: bool
    # Additional working fields used by internal graph nodes.
    policy_validation: Any
    employee: dict[str, Any]
    employee_record: Any
    start: Any
    end: Any
    type_code: str
    working_days: float
    config: dict[str, Any]
    llm_status: Optional[str]
    llm_selection_status: Optional[str]
    prompt_version: Optional[str]
    model: Optional[str]
    explanation: Optional[str]
    weights_version: Optional[str]
    validator_result: dict[str, Any]
    denied: bool
