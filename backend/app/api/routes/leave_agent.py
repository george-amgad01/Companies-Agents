"""Agent 02 (Leave Management) HTTP API.

All endpoints require an authenticated principal and enforce permissions in
the backend. Every response uses the platform's success/error envelope.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Optional

from flask import Blueprint, jsonify, request
from pydantic import ValidationError
from sqlalchemy import select

from app.api.schemas.leave import (
    AlternativeResponse,
    AppealRequest,
    AutonomyRequest,
    ConflictSettingsRequest,
    LeaveCancelRequest,
    LeaveModifyRequest,
    LeaveSubmitRequest,
    PolicyVersionRequest,
    ReviewDecisionRequest,
)
from app.core.auth import get_principal
from app.core.exceptions import CompanyAgentError, ValidationError as PlatformValidationError
from app.core.logging import get_logger
from app.core.permissions import (
    P_LEAVE_APPEAL_REVIEW,
    P_LEAVE_APPEAL_SUBMIT,
    P_LEAVE_AUTONOMY_TOGGLE,
    P_LEAVE_BALANCE_ALL,
    P_LEAVE_BALANCE_SELF,
    P_LEAVE_CANCEL_SELF,
    P_LEAVE_CONFLICT_CONFIGURE,
    P_LEAVE_MODIFY_SELF,
    P_LEAVE_OPS_READ,
    P_LEAVE_POLICY_CONFIGURE,
    P_LEAVE_READ_ALL,
    P_LEAVE_READ_SELF,
    P_LEAVE_REVIEW_DECIDE,
    P_LEAVE_REVIEW_READ,
    P_LEAVE_SUBMIT,
    P_LEAVE_TEAM_READ,
    permission_guard,
)
from app.models.leave import (
    LeaveAppeal,
    LeaveEmployee,
    LeavePolicyVersion,
    LeaveRequest,
)
from app.repositories.leave_repository import get_leave_repository

logger = get_logger(__name__)
leave_agent_bp = Blueprint("leave_agent", __name__, url_prefix="/api/agents/leave")


def _principal():
    return get_principal(request.headers, required=True)


def _require(principal, permission: str, *, employee_id: Optional[str] = None, team_id: Optional[str] = None):
    try:
        permission_guard.require(
            principal, permission, employee_id=employee_id, team_id=team_id
        )
    except CompanyAgentError:
        raise
    except Exception as exc:  # defensive: convert to platform error
        raise PlatformValidationError(str(exc)) from exc


def _body(model):
    raw = request.get_json(silent=True)
    if not isinstance(raw, dict):
        raise PlatformValidationError("A JSON object is required")
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        raise PlatformValidationError(str(exc)) from exc


def _request_or_404(request_id: str):
    row = get_leave_repository().get_request(request_id)
    if row is None:
        raise PlatformValidationError(f"Leave request not found: {request_id}", {"request_id": request_id})
    return row


def _serialize_request(row: LeaveRequest) -> dict[str, Any]:
    return {
        "request_id": row.request_id,
        "employee_id": row.employee_id,
        "type_code": row.type_code,
        "start_date": str(row.start_date),
        "end_date": str(row.end_date),
        "working_days": row.working_days,
        "status": row.status,
        "policy_version": row.policy_version_id,
        "reason": row.reason,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@leave_agent_bp.get("/demo-identities")
def demo_identities():
    """Development-only list of selectable demo identities."""
    from app.config.settings import get_settings

    if get_settings().auth.mode.strip().lower() != "development":
        return jsonify({"success": False, "error": "not_found"}), 404
    from app.demo.seed import demo_identities as identities

    return jsonify({"success": True, "identities": identities()}), 200


@leave_agent_bp.get("/status")
def status():
    principal = _principal()
    _require(principal, P_LEAVE_READ_SELF, employee_id=principal.employee_id)
    from app.agents.agent_02.config import get_leave_config

    return jsonify(
        {
            "success": True,
            "status": get_leave_config(),
            "database": get_leave_repository().status(),
        }
    ), 200


@leave_agent_bp.post("/requests")
def submit_request():
    principal = _principal()
    payload = _body(LeaveSubmitRequest)
    target = payload.employee_id or principal.employee_id
    _require(principal, P_LEAVE_SUBMIT, employee_id=target)
    from app.orchestration.orchestrator import get_orchestrator

    result = get_orchestrator().submit_task(
        agent_id="agent_02",
        input={
            "action": "request",
            "leave_type": payload.leave_type,
            "start_date": payload.start_date,
            "end_date": payload.end_date,
            "reason": payload.reason,
            "conversation_id": payload.conversation_id,
            "idempotency_key": payload.idempotency_key,
        },
        context=principal.to_context(),
    )
    return jsonify({"success": True, "task": result}), 201


@leave_agent_bp.get("/requests")
def list_requests():
    principal = _principal()
    employee_id = request.args.get("employee_id")
    status_filter = request.args.get("status")
    if employee_id is None:
        # No filter: fall back to the caller's own scope unless HR.
        if any(r in principal.roles for r in ("hr_operator", "hr_admin")):
            rows = get_leave_repository().list_requests(None, status_filter)
        else:
            if not principal.employee_id:
                raise CompanyAgentError(
                    "No employee context on this identity",
                    code="forbidden",
                    status_code=403,
                )
            rows = get_leave_repository().list_requests(
                principal.employee_id, status_filter
            )
        return jsonify(
            {"success": True, "requests": [_serialize_request(r) for r in rows], "count": len(rows)}
        ), 200
    if employee_id == principal.employee_id:
        _require(principal, P_LEAVE_READ_SELF, employee_id=employee_id)
    else:
        _require(principal, P_LEAVE_READ_ALL, employee_id=employee_id)
    rows = get_leave_repository().list_requests(employee_id, status_filter)
    return jsonify({"success": True, "requests": [_serialize_request(r) for r in rows], "count": len(rows)}), 200


@leave_agent_bp.get("/requests/<request_id>")
def get_request(request_id: str):
    principal = _principal()
    row = _request_or_404(request_id)
    _require(principal, P_LEAVE_READ_ALL if row.employee_id != principal.employee_id else P_LEAVE_READ_SELF,
             employee_id=row.employee_id)
    return jsonify({"success": True, "request": _serialize_request(row)}), 200


@leave_agent_bp.patch("/requests/<request_id>")
def modify_request(request_id: str):
    principal = _principal()
    payload = _body(LeaveModifyRequest)
    row = _request_or_404(request_id)
    _require(principal, P_LEAVE_MODIFY_SELF, employee_id=row.employee_id)
    from app.orchestration.orchestrator import get_orchestrator

    result = get_orchestrator().submit_task(
        agent_id="agent_02",
        input={
            "action": "modify",
            "request_id": request_id,
            "start_date": payload.start_date,
            "end_date": payload.end_date,
            "idempotency_key": payload.idempotency_key,
        },
        context=principal.to_context(),
    )
    return jsonify({"success": True, "task": result}), 200


@leave_agent_bp.post("/requests/<request_id>/cancel")
def cancel_request(request_id: str):
    principal = _principal()
    payload = _body(LeaveCancelRequest)
    row = _request_or_404(request_id)
    _require(principal, P_LEAVE_CANCEL_SELF, employee_id=row.employee_id)
    from app.orchestration.orchestrator import get_orchestrator

    result = get_orchestrator().submit_task(
        agent_id="agent_02",
        input={
            "action": "cancel",
            "request_id": request_id,
            "reason": payload.reason,
            "idempotency_key": payload.idempotency_key,
        },
        context=principal.to_context(),
    )
    return jsonify({"success": True, "task": result}), 202


@leave_agent_bp.get("/balance")
def balance():
    principal = _principal()
    employee_id = request.args.get("employee_id") or principal.employee_id
    permission = P_LEAVE_BALANCE_ALL if employee_id != principal.employee_id else P_LEAVE_BALANCE_SELF
    _require(principal, permission, employee_id=employee_id)
    from app.agents.agent_02.ledger import BalanceLedgerService

    snapshot = BalanceLedgerService().snapshot(
        str(employee_id), request.args.get("leave_type") or "annual"
    )
    return jsonify({"success": True, "balance": snapshot}), 200


@leave_agent_bp.get("/team-availability")
def team_availability():
    principal = _principal()
    team_id = request.args.get("team_id") or principal.team_id
    own_team = bool(principal.team_id) and team_id == principal.team_id
    if not own_team:
        _require(principal, P_LEAVE_TEAM_READ, team_id=team_id)
    from app.agents.agent_02.availability import TeamAvailabilityService

    start_raw = request.args.get("start_date")
    end_raw = request.args.get("end_date")
    if not start_raw or not end_raw:
        raise PlatformValidationError("start_date and end_date are required")
    start, end = date.fromisoformat(start_raw), date.fromisoformat(end_raw)
    service = TeamAvailabilityService()
    analysis = service.analyze(team_id, start, end, str(principal.employee_id or ""), [])
    return jsonify({"success": True, "availability": analysis}), 200


@leave_agent_bp.get("/reviews")
def reviews():
    principal = _principal()
    _require(principal, P_LEAVE_REVIEW_READ)
    repo = get_leave_repository()
    with repo.session_scope() as session:
        requests = list(
            session.scalars(
                select(LeaveRequest).where(LeaveRequest.status == "HUMAN_REVIEW")
            ).all()
        )
        appeals = list(
            session.scalars(
                select(LeaveAppeal).where(
                    LeaveAppeal.status.in_(["APPEAL_SUBMITTED", "APPEAL_UNDER_REVIEW"])
                )
            ).all()
        )
    return jsonify(
        {
            "success": True,
            "human_review_requests": [_serialize_request(r) for r in requests],
            "appeals": [
                {
                    "appeal_id": a.appeal_id,
                    "request_id": a.request_id,
                    "status": a.status,
                    "reason": a.reason,
                }
                for a in appeals
            ],
        }
    ), 200


@leave_agent_bp.post("/reviews/<appeal_id>/decision")
def review_decision(appeal_id: str):
    principal = _principal()
    payload = _body(ReviewDecisionRequest)
    _require(principal, P_LEAVE_REVIEW_DECIDE)
    from app.orchestration.orchestrator import get_orchestrator

    result = get_orchestrator().submit_task(
        agent_id="agent_02",
        input={
            "action": "review_decision",
            "request_id": appeal_id,
            "decision": payload.decision,
            "reviewer_note": payload.reason,
            "idempotency_key": payload.idempotency_key,
        },
        context=principal.to_context(),
    )
    return jsonify({"success": True, "task": result}), 200


@leave_agent_bp.post("/appeals")
def submit_appeal():
    principal = _principal()
    payload = _body(AppealRequest)
    _require(principal, P_LEAVE_APPEAL_SUBMIT)
    from app.orchestration.orchestrator import get_orchestrator

    result = get_orchestrator().submit_task(
        agent_id="agent_02",
        input={
            "action": "appeal",
            "request_id": request.args.get("request_id"),
            "appeal_reason": payload.reason,
            "idempotency_key": payload.idempotency_key,
        },
        context=principal.to_context(),
    )
    return jsonify({"success": True, "task": result}), 201


@leave_agent_bp.get("/appeals/<appeal_id>")
def get_appeal(appeal_id: str):
    principal = _principal()
    row = get_leave_repository().get_appeal(appeal_id)
    if row is None:
        raise PlatformValidationError(f"Appeal not found: {appeal_id}")
    _require(principal, P_LEAVE_APPEAL_REVIEW)
    return jsonify(
        {
            "success": True,
            "appeal": {
                "appeal_id": row.appeal_id,
                "request_id": row.request_id,
                "status": row.status,
                "reviewer": row.reviewer,
                "decision": row.decision,
            },
        }
    ), 200


@leave_agent_bp.get("/requests/<request_id>/decision-history")
def decision_history(request_id: str):
    principal = _principal()
    row = _request_or_404(request_id)
    _require(principal, P_LEAVE_READ_ALL if row.employee_id != principal.employee_id else P_LEAVE_READ_SELF,
             employee_id=row.employee_id)
    history = get_leave_repository().get_decision_history(request_id)
    return jsonify({"success": True, "history": history}), 200


@leave_agent_bp.get("/policies")
def list_policies():
    principal = _principal()
    _require(principal, P_LEAVE_POLICY_CONFIGURE)
    rows = get_leave_repository().list_policies(request.args.get("type_code"))
    return jsonify(
        {
            "success": True,
            "policies": [
                {
                    "id": r.id,
                    "type_code": r.type_code,
                    "version": r.version,
                    "effective_from": str(r.effective_from),
                    "approved": r.approved,
                    "source": r.source,
                    "rules": r.rules,
                }
                for r in rows
            ],
        }
    ), 200


@leave_agent_bp.post("/policies")
def create_policy():
    principal = _principal()
    payload = _body(PolicyVersionRequest)
    _require(principal, P_LEAVE_POLICY_CONFIGURE)
    import uuid

    row = get_leave_repository().create_policy_version(
        {
            "id": f"pol_{uuid.uuid4().hex[:16]}",
            "type_code": payload.type_code,
            "version": payload.version,
            "effective_from": date.fromisoformat(payload.effective_from),
            "effective_to": date.fromisoformat(payload.effective_to) if payload.effective_to else None,
            "accrual_mode": payload.accrual_mode,
            "rules": payload.rules,
            "source": payload.source,
            "approved": payload.approved,
            "approved_by": principal.actor_id if payload.approved else None,
        }
    )
    get_leave_repository().append_audit(
        "leave_policy", row.id, "POLICY_VERSION_CREATED", principal.actor_id,
        {"version": row.version, "approved": row.approved},
    )
    return jsonify({"success": True, "policy": {"id": row.id, "version": row.version}}), 201


@leave_agent_bp.get("/conflict-settings")
def get_conflict_settings():
    principal = _principal()
    _require(principal, P_LEAVE_CONFLICT_CONFIGURE)
    row = get_leave_repository().get_conflict_settings(request.args.get("version"))
    return jsonify(
        {
            "success": True,
            "settings": None
            if row is None
            else {
                "version": row.version,
                "weights": row.weights,
                "window_minutes": row.window_minutes,
                "deterministic_fallback_allowed": row.deterministic_fallback_allowed,
                "approved": row.approved,
            },
        }
    ), 200


@leave_agent_bp.post("/conflict-settings")
def create_conflict_settings():
    principal = _principal()
    payload = _body(ConflictSettingsRequest)
    _require(principal, P_LEAVE_CONFLICT_CONFIGURE)
    row = get_leave_repository().create_conflict_settings(
        {
            "version": payload.version,
            "weights": payload.weights,
            "window_minutes": payload.window_minutes,
            "deterministic_fallback_allowed": payload.deterministic_fallback_allowed,
            "approved": payload.approved,
            "approved_by": payload.approved_by or (principal.actor_id if payload.approved else None),
        }
    )
    return jsonify({"success": True, "settings": {"id": row.id, "version": row.version}}), 201


@leave_agent_bp.post("/autonomy/toggle")
def toggle_autonomy():
    principal = _principal()
    payload = _body(AutonomyRequest)
    _require(principal, P_LEAVE_AUTONOMY_TOGGLE)
    from app.agents.agent_02.execution import ExecutionService

    result = ExecutionService().set_autonomy(
        payload.mode, principal.actor_id, payload.kill_switch
    )
    return jsonify({"success": True, "autonomy": result}), 200


@leave_agent_bp.get("/metrics")
def metrics():
    """Operational aggregates derived from authoritative tables (no PII)."""
    principal = _principal()
    _require(principal, P_LEAVE_OPS_READ)
    from collections import Counter
    from sqlalchemy import func as sa_func

    repo = get_leave_repository()
    with repo.session_scope() as session:
        request_statuses = dict(
            session.query(LeaveRequest.status, sa_func.count())
            .group_by(LeaveRequest.status)
            .all()
        )
        decision_levels = dict(
            session.query(LeaveDecisionRecord.level, sa_func.count())
            .group_by(LeaveDecisionRecord.level)
            .all()
        )
        llm_statuses = dict(
            session.query(LeaveDecisionRecord.llm_status, sa_func.count())
            .group_by(LeaveDecisionRecord.llm_status)
            .all()
        )
    outbox = repo.outbox_stats()
    return jsonify(
        {
            "success": True,
            "metrics": {
                "requests_by_status": request_statuses,
                "decisions_by_level": decision_levels,
                "llm_statuses": llm_statuses,
                "outbox": outbox,
                "worker": repo.worker_heartbeat(),
            },
        }
    ), 200


@leave_agent_bp.get("/outbox")
def outbox_status():
    principal = _principal()
    _require(principal, P_LEAVE_OPS_READ)
    return jsonify({"success": True, "outbox": get_leave_repository().outbox_stats()}), 200
