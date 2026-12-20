"""Agent 02's private internal LangGraph.

This graph is an implementation detail invoked by ``Agent02.execute_with_context``.
It is NOT a second platform orchestrator: the central orchestrator still owns
task lifecycle, routing and persistence of task records.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from langgraph.graph import END, StateGraph

from app.agents.agent_02.availability import TeamAvailabilityService
from app.agents.agent_02.calendar import WorkCalendarService
from app.agents.agent_02.conflict import ConflictResolutionEngine
from app.agents.agent_02.config import get_leave_config
from app.agents.agent_02.decision import DecisionEngine, DecisionValidator
from app.agents.agent_02.execution import ExecutionService
from app.agents.agent_02.llm import extract_request, select_candidate
from app.agents.agent_02.schemas import CandidateView
from app.agents.agent_02.policy import PolicyEngine
from app.agents.agent_02.schemas import LeaveRequestInput
from app.agents.agent_02.state import LeaveAgentState
from app.core.auth import Principal, execution_principal
from app.core.logging import get_logger
from app.core.permissions import (
    P_LEAVE_APPEAL_SUBMIT,
    P_LEAVE_DECISION_EXECUTE,
    P_LEAVE_SUBMIT,
    authorization_error_message,
    permission_guard,
)
from app.repositories.leave_repository import LeaveRepository, get_leave_repository

logger = get_logger(__name__)


class LeaveWorkflow:
    def __init__(
        self,
        repository: Optional[LeaveRepository] = None,
        llm_client: Any = None,
    ) -> None:
        self.repository = repository or get_leave_repository()
        self.llm_client = llm_client
        self.policy = PolicyEngine(self.repository)
        self.ledger_service = __import__(
            "app.agents.agent_02.ledger", fromlist=["BalanceLedgerService"]
        ).BalanceLedgerService(self.repository)
        self.availability = TeamAvailabilityService(self.repository)
        self.conflict = ConflictResolutionEngine(self.repository)
        self.decision = DecisionEngine()
        self.validator = DecisionValidator()
        self.execution = ExecutionService(self.repository)

    # -- nodes ---------------------------------------------------------------
    def understand_request(self, state: LeaveAgentState) -> LeaveAgentState:
        raw = dict(state.get("input") or {})
        try:
            parsed = LeaveRequestInput.model_validate(raw)
        except Exception as exc:
            state["status"] = "failed"
            state["error"] = f"Invalid leave request input: {exc}"
            state["response_message"] = state["error"]
            return state
        state["validated_request"] = parsed.model_dump()
        state["action"] = parsed.action
        if parsed.action == "request" and parsed.message:
            extracted = extract_request(parsed.message, client=self.llm_client)
            state["draft_request"] = extracted.get("draft") or {}
            state["llm_status"] = extracted.get("status")
            state["prompt_version"] = extracted.get("prompt_version")
            state["model"] = extracted.get("model")
        else:
            state["draft_request"] = {}
            state["llm_status"] = "not_needed"
        return state

    def _merged_value(self, state: LeaveAgentState, name: str) -> Any:
        validated = state.get("validated_request") or {}
        draft = state.get("draft_request") or {}
        return validated.get(name) or draft.get(name)

    def validate_input(self, state: LeaveAgentState) -> LeaveAgentState:
        action = state.get("action", "request")
        if action != "request":
            state["missing_fields"] = []
            return state
        missing: list[str] = []
        for field in ("leave_type", "start_date", "end_date"):
            if not self._merged_value(state, field):
                missing.append(field)
        employee_id = state.get("actor", {}).get("employee_id") or self._merged_value(
            state, "employee_id"
        )
        if not employee_id:
            missing.append("employee_id")
        state["missing_fields"] = missing
        if missing:
            state["decision_level"] = "needs_information"
            state["decision_reason"] = "Required leave information is missing."
        return state

    def load_context_and_authorize(self, state: LeaveAgentState) -> LeaveAgentState:
        actor_data = dict(state.get("actor") or {})
        principal = Principal(
            actor_id=str(actor_data.get("actor_id") or actor_data.get("actor") or "unknown"),
            roles=frozenset(actor_data.get("roles") or []),
            employee_id=actor_data.get("employee_id"),
            team_id=actor_data.get("team_id"),
            tenant_id=actor_data.get("tenant_id"),
            source=str(actor_data.get("principal_source") or "context"),
        )
        action = state.get("action", "request")
        target_employee = self._merged_value(state, "employee_id") or principal.employee_id
        permission = P_LEAVE_APPEAL_SUBMIT if action == "appeal" else P_LEAVE_SUBMIT
        try:
            permission_guard.require(principal, permission, employee_id=target_employee)
        except Exception as exc:
            state["denied"] = True
            state["status"] = "failed"
            state["error"] = authorization_error_message(exc)
            state["response_message"] = state["error"]
            return state
        employee = self.repository.get_employee(str(target_employee)) if target_employee else None
        state["employee"] = {
            "employee_id": employee.employee_id if employee else None,
            "team_id": employee.team_id if employee else None,
            "employment_status": employee.employment_status if employee else None,
            "hire_date": str(employee.hire_date) if employee and employee.hire_date else None,
            "email": employee.email if employee else None,
            "exists": employee is not None,
        }
        state["employee_record"] = employee
        state["denied"] = False
        return state

    def evaluate(self, state: LeaveAgentState) -> LeaveAgentState:
        validated = state.get("validated_request") or {}
        draft = state.get("draft_request") or {}
        raw_type = str(self._merged_value(state, "leave_type") or "annual")
        type_code = self.repository.resolve_leave_type(raw_type)
        start_raw = self._merged_value(state, "start_date")
        end_raw = self._merged_value(state, "end_date")
        try:
            start = date.fromisoformat(str(start_raw))
            end = date.fromisoformat(str(end_raw))
        except (TypeError, ValueError):
            state["decision_level"] = "needs_information"
            state["decision_reason"] = "Dates could not be parsed."
            return state
        employee = state.get("employee_record")
        holidays = self.repository.get_holidays(start, end)
        calendar = WorkCalendarService(holidays)
        policy_result = self.policy.validate(employee, type_code, start, end, calendar=calendar)
        working_days = policy_result.working_days
        coverage = self.availability.analyze(
            state.get("employee", {}).get("team_id"),
            start,
            end,
            str(state.get("employee", {}).get("employee_id") or ""),
            calendar.working_days_between(start, end, policy_result.rules.get("weekmask")),
        )
        balance = self.ledger_service.snapshot(
            str(state.get("employee", {}).get("employee_id")), type_code
        )
        config = get_leave_config()
        level, reason = self.decision.classify(
            policy_result,
            balance,
            coverage,
            working_days,
            config,
            missing_fields=state.get("missing_fields"),
        )
        state.update(
            {
                "type_code": type_code,
                "start": start,
                "end": end,
                "working_days": working_days,
                "calendar_result": {
                    "working_days": working_days,
                    "holidays": [str(h) for h in sorted(holidays)],
                },
                "policy_version_id": policy_result.policy_version_id,
                "policy_validation": policy_result,
                "balance_snapshot": balance,
                "coverage_snapshot": coverage,
                "decision_level": level,
                "decision_reason": reason,
                "config": config,
            }
        )
        return state

    def handle_conflict(self, state: LeaveAgentState) -> LeaveAgentState:
        start, end = state["start"], state["end"]
        requests = self.repository.active_requests_for_range(start, end)
        team_id = state.get("employee", {}).get("team_id")
        rule = self.repository.get_coverage_rule(team_id, start) if team_id else None
        if rule is None:
            state["decision_level"] = "human_review"
            state["decision_reason"] = "No approved coverage rule for conflict resolution."
            return state
        team_size = self.availability._team_size(team_id)
        capacity = max(0, team_size - int(rule.min_coverage))
        allocations = self.conflict.feasible_allocations(requests, capacity)
        settings = self.repository.get_conflict_settings()
        weights = settings.weights if settings else None
        ranked = self.conflict.rank(allocations, weights)
        candidates = self.conflict.candidate_views(ranked)
        state["feasible_candidates"] = [c.model_dump() for c in candidates]
        state["weights_version"] = settings.version if settings else "v1"
        if not candidates:
            state["decision_level"] = "human_review"
            state["decision_reason"] = "No feasible allocation exists."
            return state
        winner = candidates[0].candidate_id
        selection = select_candidate(
            candidates,
            deterministic_winner=winner,
            client=self.llm_client,
        )
        state["llm_selection_status"] = selection["status"]
        state["model"] = selection.get("model") or state.get("model")
        selected = winner
        if selection["status"] == "success":
            selected = selection["selection"]["selected_candidate_id"]
            state["explanation"] = selection["selection"]["explanation"]
        elif selection["status"] in {"not_configured", "unavailable", "timeout", "error"}:
            if not (settings and settings.deterministic_fallback_allowed):
                state["decision_level"] = "human_review"
                state["decision_reason"] = (
                    f"AI selection unavailable ({selection['status']}); deterministic fallback is not approved."
                )
                return state
            state["explanation"] = "Deterministic fallback selected the highest-scored feasible allocation."
        else:
            if not (settings and settings.deterministic_fallback_allowed):
                state["decision_level"] = "human_review"
                state["decision_reason"] = "AI output failed deterministic validation; human review required."
                return state
            state["explanation"] = "Invalid AI output; deterministic fallback applied."
        if not self.conflict.validate_selection(selected, candidates):
            state["decision_level"] = "human_review"
            state["decision_reason"] = "Selected candidate is outside the feasible set."
            return state
        state["selected_candidate_id"] = selected
        state["decision_level"] = "conflict_resolved"
        return state

    def finalize_decision(self, state: LeaveAgentState) -> LeaveAgentState:
        action = state.get("action", "request")
        validated = state.get("validated_request") or {}
        config = state.get("config") or {}
        level = state.get("decision_level", "human_review")
        idempotency_key = str(
            validated.get("idempotency_key")
            or state.get("task_id")
            or state.get("conversation_id")
            or "unknown"
        ) + ":leave"
        employee_id = str(state.get("employee", {}).get("employee_id") or "")
        type_code = str(state.get("type_code") or "annual")
        start, end = state.get("start"), state.get("end")
        explanation = state.get("explanation") or state.get("decision_reason") or ""
        actor = str(state.get("actor", {}).get("actor_id") or "agent_02_exec")
        policy = state.get("policy_validation")
        try:
            permission_guard.require(
                Principal(
                    actor_id=actor,
                    roles=frozenset(state.get("actor", {}).get("roles") or ["employee"]),
                    employee_id=employee_id,
                    source=str(state.get("actor", {}).get("principal_source") or "context"),
                ),
                P_LEAVE_DECISION_EXECUTE,
            )
            authorized = True
        except Exception:
            # The internal agent execution identity is always available to the
            # service; the request actor is not authorized to execute.
            authorized = permission_guard.can(
                execution_principal(), P_LEAVE_DECISION_EXECUTE
            )
        if not authorized:
            state["decision_level"] = "human_review"
            state["decision_reason"] = "No valid execution principal."
            level = "human_review"

        if level in {"needs_information"}:
            state["execution_result"] = {"result": "needs_information", "missing_fields": state.get("missing_fields")}
        elif level in {"rejected"}:
            state["execution_result"] = self.execution.reject(
                employee_id=employee_id,
                type_code=type_code,
                start=start,
                end=end,
                reason=explanation,
                policy=policy,
                conversation_id=state.get("conversation_id"),
                idempotency_key=idempotency_key,
                actor=actor,
            )
        elif level in {"autonomous_approval", "conflict_resolved"}:
            validator_result = self.validator.validate(
                level,
                policy,
                state.get("balance_snapshot", {}),
                state.get("coverage_snapshot", {}),
                float(state.get("working_days") or 0),
                                [CandidateView(**c) for c in state.get("feasible_candidates", [])],
                state.get("selected_candidate_id"),
            )
            state["validator_result"] = validator_result
            if not validator_result["ok"]:
                state["execution_result"] = self.execution.human_review(
                    employee_id=employee_id,
                    type_code=type_code,
                    start=start,
                    end=end,
                    reason="Deterministic validation failed.",
                    policy=policy,
                    conversation_id=state.get("conversation_id"),
                    idempotency_key=idempotency_key,
                    actor=actor,
                    evidence=validator_result,
                )
                state["decision_level"] = "human_review"
            else:
                mode = str(config.get("autonomy_mode") or "simulation")
                autonomous = bool(config.get("autonomous_writes_allowed"))
                if mode == "simulation":
                    state["execution_result"] = self.execution.simulate(
                        state["decision_level"], explanation, {"working_days": state.get("working_days")}
                    )
                elif mode == "shadow":
                    state["execution_result"] = self.execution.shadow_decision(
                        employee_id=employee_id,
                        type_code=type_code,
                        decision_level=state["decision_level"],
                        explanation=explanation,
                        policy=policy,
                        idempotency_key=idempotency_key,
                        weights_version=state.get("weights_version"),
                        prompt_version=state.get("prompt_version"),
                        model=state.get("model"),
                        llm_status=state.get("llm_status") or state.get("llm_selection_status"),
                    )
                elif mode in {"limited", "controlled"} and autonomous:
                    state["execution_result"] = self.execution.approve(
                        employee_id=employee_id,
                        type_code=type_code,
                        start=start,
                        end=end,
                        working_days=float(state.get("working_days") or 0),
                        policy=policy,
                        explanation=explanation,
                        decision_level=state["decision_level"],
                        conversation_id=state.get("conversation_id"),
                        idempotency_key=idempotency_key,
                        actor="agent_02_exec",
                        weights_version=state.get("weights_version"),
                        prompt_version=state.get("prompt_version"),
                        model=state.get("model"),
                        llm_status=state.get("llm_status") or state.get("llm_selection_status"),
                        selected_candidate_id=state.get("selected_candidate_id"),
                        validator_result=validator_result,
                        employee_email=state.get("employee", {}).get("email"),
                    )
                else:
                    state["decision_level"] = "human_review"
                    state["execution_result"] = self.execution.human_review(
                        employee_id=employee_id,
                        type_code=type_code,
                        start=start,
                        end=end,
                        reason="Autonomous execution is disabled; human review required.",
                        policy=policy,
                        conversation_id=state.get("conversation_id"),
                        idempotency_key=idempotency_key,
                        actor=actor,
                        evidence={"autonomy_mode": mode},
                    )
        else:
            state["execution_result"] = self.execution.human_review(
                employee_id=employee_id,
                type_code=type_code,
                start=start,
                end=end,
                reason=explanation or "Human review required.",
                policy=policy,
                conversation_id=state.get("conversation_id"),
                idempotency_key=idempotency_key,
                actor=actor,
                evidence={"coverage": state.get("coverage_snapshot")},
            )
        return state

    def format_response(self, state: LeaveAgentState) -> LeaveAgentState:
        execution = state.get("execution_result") or {}
        state["output"] = {
            "agent_id": "agent_02",
            "result": execution.get("result", "needs_information"),
            "action": state.get("action", "request"),
            "status": "completed",
            "decision_level": state.get("decision_level"),
            "request_id": execution.get("request_id"),
            "explanation": execution.get("explanation") or state.get("decision_reason"),
            "policy_version": state.get("policy_version_id"),
            "implemented": True,
            "data": execution,
        }
        state["status"] = "completed"
        return state

    # -- graph ---------------------------------------------------------------
    def build(self):
        workflow = StateGraph(LeaveAgentState)
        workflow.add_node("understand_request", self.understand_request)
        workflow.add_node("validate_input", self.validate_input)
        workflow.add_node("load_context_and_authorize", self.load_context_and_authorize)
        workflow.add_node("evaluate", self.evaluate)
        workflow.add_node("handle_conflict", self.handle_conflict)
        workflow.add_node("finalize_decision", self.finalize_decision)
        workflow.add_node("format_response", self.format_response)
        workflow.set_entry_point("understand_request")
        workflow.add_edge("understand_request", "validate_input")
        workflow.add_conditional_edges(
            "validate_input",
            lambda s: "format_response" if s.get("missing_fields") or s.get("status") == "failed" else "load_context_and_authorize",
        )
        workflow.add_conditional_edges(
            "load_context_and_authorize",
            lambda s: "format_response" if s.get("denied") else "evaluate",
        )
        workflow.add_conditional_edges(
            "evaluate",
            lambda s: "handle_conflict" if s.get("decision_level") == "conflict" else "finalize_decision",
        )
        workflow.add_edge("handle_conflict", "finalize_decision")
        workflow.add_edge("finalize_decision", "format_response")
        workflow.add_edge("format_response", END)
        return workflow.compile()


def build_leave_graph(workflow: Optional[LeaveWorkflow] = None):
    return (workflow or LeaveWorkflow()).build()
