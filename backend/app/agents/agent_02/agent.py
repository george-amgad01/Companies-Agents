"""Agent 02 — Autonomous AI Leave Management Agent.

Contract adapter around the platform's ``BaseAgent``. Business logic lives in
the private internal graph and the deterministic services. This class owns
authentication/authorization boundaries and structured output only.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from app.agents.agent_02.config import get_leave_config
from app.agents.agent_02.execution import ExecutionService
from app.agents.agent_02.graph import LeaveWorkflow, build_leave_graph
from app.agents.agent_02.ledger import BalanceLedgerService
from app.agents.agent_02.policy import PolicyEngine
from app.agents.agent_02.schemas import LeaveRequestInput, safe_validation_message
from app.agents.base.base_agent import BaseAgent
from app.core.auth import Principal
from app.core.logging import get_logger
from app.core.permissions import (
    P_LEAVE_APPEAL_SUBMIT,
    P_LEAVE_BALANCE_ALL,
    P_LEAVE_BALANCE_SELF,
    P_LEAVE_CANCEL_SELF,
    P_LEAVE_MODIFY_SELF,
    P_LEAVE_POLICY_CONFIGURE,
    P_LEAVE_REVIEW_DECIDE,
    P_LEAVE_SUBMIT,
    authorization_error_message,
    permission_guard,
)
from app.repositories.leave_repository import LeaveRepository, get_leave_repository

logger = get_logger(__name__)


class Agent02(BaseAgent):
    """Autonomous, policy-bounded leave management specialist."""

    agent_id = "agent_02"
    name = "Leave Management"
    description = (
        "Autonomous AI leave management: understands leave requests, validates "
        "effective company policy, uses an authoritative ledger, evaluates team "
        "coverage, resolves eligible conflicts within configured limits, and "
        "executes only validated and authorized operations."
    )
    agent_type = None
    status = "ready"
    implementation_status = "ready"
    registration_status = "registered"
    capabilities = [
        "leave.request.understand",
        "leave.policy.validate",
        "leave.duration.calculate",
        "leave.balance.ledger",
        "leave.coverage.check",
        "leave.conflict.resolve",
        "leave.decision.execute",
        "leave.cancellation",
        "leave.appeal",
        "leave.human_review",
        "leave.audit",
        "leave.notification",
    ]
    input_schema: dict[str, Any] = LeaveRequestInput.model_json_schema()
    output_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "agent_id": {"type": "string"},
            "result": {"type": "string"},
            "action": {"type": "string"},
            "status": {"type": "string"},
            "decision_level": {"type": "string"},
            "request_id": {"type": "string"},
            "explanation": {"type": "string"},
            "policy_version": {"type": "string"},
            "implemented": {"type": "boolean"},
            "data": {"type": "object"},
        },
    }
    permission_requirements = ["leave:request:submit", "leave:decision:execute"]
    execution_interface = "orchestrator_dispatch"

    def __init__(
        self,
        repository: Optional[LeaveRepository] = None,
        llm_client: Any = None,
    ) -> None:
        super().__init__()
        self.repository = repository or get_leave_repository()
        self.llm_client = llm_client
        self.workflow = LeaveWorkflow(self.repository, llm_client)
        self._graph = build_leave_graph(self.workflow)
        self.execution = ExecutionService(self.repository)
        self.ledger = BalanceLedgerService(self.repository)
        self.policy = PolicyEngine(self.repository)

    def validate_input(self, input: dict[str, Any]) -> bool:
        if not isinstance(input, dict):
            return False
        try:
            LeaveRequestInput.model_validate(input)
            return True
        except Exception:
            return False

    def execute(self, input: dict[str, Any]) -> dict[str, Any]:
        # No context means no authenticated principal: fail closed.
        return self.execute_with_context(input, None)

    def execute_with_context(
        self, input: dict[str, Any], context: Optional[dict[str, Any]] = None
    ) -> dict[str, Any]:
        if not isinstance(input, dict):
            return self.report_error(ValueError("Invalid input: expected a JSON object"))
        try:
            parsed = LeaveRequestInput.model_validate(input)
        except Exception as exc:
            return self.report_error(ValueError(safe_validation_message(exc)))

        context = dict(context or {})
        principal = Principal(
            actor_id=str(context.get("actor_id") or context.get("actor") or ""),
            roles=frozenset(context.get("roles") or []),
            employee_id=context.get("employee_id"),
            team_id=context.get("team_id"),
            tenant_id=context.get("tenant_id"),
            source=str(context.get("principal_source") or "context"),
        )
        if not principal.actor_id:
            return self.report_error(PermissionError("Authenticated principal required"))

        try:
            if parsed.action == "request":
                return self._run_request(parsed, context, principal)
            return self._run_operation(parsed, principal)
        except PermissionError as exc:
            return self.report_error(exc)
        except ValueError as exc:
            return {
                "agent_id": self.agent_id,
                "result": "validation_error",
                "action": parsed.action,
                "status": "failed",
                "error": True,
                "message": str(exc),
                "implemented": True,
            }
        except Exception as exc:
            logger.exception("Agent 02 execution failed")
            return self.report_error(exc)

    def _run_request(
        self, parsed: LeaveRequestInput, context: dict[str, Any], principal: Principal
    ) -> dict[str, Any]:
        from app.agents.agent_02.state import LeaveAgentState

        initial: LeaveAgentState = {
            "task_id": str(context.get("task_id") or ""),
            "agent_id": self.agent_id,
            "input": parsed.model_dump(),
            "status": "submitted",
            "actor": principal.to_context(),
            "conversation_id": parsed.conversation_id,
            "current_step": "understand_request",
        }
        final = self._graph.invoke(initial)
        output = dict(final.get("output") or {})
        output["agent_id"] = self.agent_id
        return output

    def _require(self, principal: Principal, permission: str, *, employee_id: Optional[str] = None) -> None:
        try:
            permission_guard.require(principal, permission, employee_id=employee_id)
        except Exception as exc:
            raise PermissionError(authorization_error_message(exc)) from exc

    def _run_operation(self, parsed: LeaveRequestInput, principal: Principal) -> dict[str, Any]:
        action = parsed.action
        employee_id = parsed.employee_id or principal.employee_id
        config = get_leave_config()

        if action == "status":
            self._require(principal, P_LEAVE_BALANCE_SELF, employee_id=employee_id)
            return {
                "agent_id": self.agent_id,
                "result": "success",
                "action": "status",
                "status": "completed",
                "implemented": True,
                "data": {
                    **config,
                    "database": self.repository.status(),
                    "actions": [
                        "request", "status", "balance", "cancel", "modify",
                        "respond_alternative", "appeal", "review_decision", "configure",
                    ],
                },
            }

        if action == "balance":
            self._require(principal, P_LEAVE_BALANCE_SELF, employee_id=employee_id)
            snapshot = self.ledger.snapshot(str(employee_id), parsed.leave_type or "annual")
            return {
                "agent_id": self.agent_id,
                "result": "success",
                "action": "balance",
                "status": "completed",
                "implemented": True,
                "data": snapshot,
            }

        if action == "cancel":
            self._require(principal, P_LEAVE_CANCEL_SELF, employee_id=employee_id)
            if not parsed.request_id:
                raise ValueError("request_id is required to cancel")
            result = self.execution.cancel(
                request_id=parsed.request_id,
                actor=principal.actor_id,
                reason=parsed.reason or "Employee cancellation",
                idempotency_key=parsed.idempotency_key or f"cancel:{parsed.request_id}",
            )
            return {
                "agent_id": self.agent_id, "result": result["result"], "action": action,
                "status": "completed", "implemented": True, "data": result,
            }

        if action == "modify":
            self._require(principal, P_LEAVE_MODIFY_SELF, employee_id=employee_id)
            if not parsed.request_id or not parsed.start_date or not parsed.end_date:
                raise ValueError("request_id, start_date and end_date are required to modify")
            request = self.repository.get_request(parsed.request_id)
            if request is None:
                raise ValueError("Leave request not found")
            employee = self.repository.get_employee(request.employee_id)
            start, end = date.fromisoformat(parsed.start_date), date.fromisoformat(parsed.end_date)
            validation = self.policy.validate(
                employee, request.type_code, start, end
            )
            if not validation.ok:
                raise ValueError(validation.message)
            result = self.execution.modify_request(
                request_id=request.request_id,
                new_start=start,
                new_end=end,
                policy=validation,
                working_days=validation.working_days,
                actor=principal.actor_id,
                idempotency_key=parsed.idempotency_key or f"modify:{request.request_id}:{start}:{end}",
            )
            return {
                "agent_id": self.agent_id, "result": result["result"], "action": action,
                "status": "completed", "implemented": True, "data": result,
            }

        if action == "appeal":
            self._require(principal, P_LEAVE_APPEAL_SUBMIT, employee_id=employee_id)
            if not parsed.request_id or not parsed.appeal_reason:
                raise ValueError("request_id and appeal_reason are required")
            result = self.execution.appeal(
                request_id=parsed.request_id,
                actor=principal.actor_id,
                reason=parsed.appeal_reason,
                idempotency_key=parsed.idempotency_key or f"appeal:{parsed.request_id}:{principal.actor_id}",
            )
            return {
                "agent_id": self.agent_id, "result": result["result"], "action": action,
                "status": "completed", "implemented": True, "data": result,
            }

        if action == "review_decision":
            self._require(principal, P_LEAVE_REVIEW_DECIDE)
            if not parsed.request_id and not parsed.conversation_id:
                # request_id may be supplied as appeal id via conversation_id field
                raise ValueError("request_id is required")
            appeal_id = parsed.conversation_id or parsed.request_id
            result = self.execution.decide_appeal(
                appeal_id=appeal_id,
                reviewer=principal.actor_id,
                decision=parsed.decision or "reject",
                reason=parsed.reviewer_note or "Human review decision",
                idempotency_key=parsed.idempotency_key or f"review:{appeal_id}",
            )
            return {
                "agent_id": self.agent_id, "result": result["result"], "action": action,
                "status": "completed", "implemented": True, "data": result,
            }

        if action == "configure":
            self._require(principal, P_LEAVE_POLICY_CONFIGURE)
            raise ValueError("Use /api/agents/leave/policies or /api/agents/leave/autonomy/toggle")

        raise ValueError(f"Unsupported action: {action}")


Agent02Legacy = Agent02
