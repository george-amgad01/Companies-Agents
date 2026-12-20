"""Transactional execution service for Agent 02.

All durable business effects happen here, inside short database transactions.
Notifications are written to the outbox in the same transaction; no SMTP call
is made here. Every consequential operation is idempotent by a database key.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.agent_02.calendar import WorkCalendarService
from app.agents.agent_02.config import get_leave_config
from app.agents.agent_02.ledger import BalanceLedgerService
from app.agents.agent_02.policy import PolicyValidation
from app.core.logging import get_logger
from app.repositories.leave_repository import LeaveRepository, get_leave_repository

logger = get_logger(__name__)


def _log_decision(event: str, **fields: Any) -> None:
    """Structured, PII-free operational log line."""
    safe = " ".join(f"{key}={value}" for key, value in sorted(fields.items()))
    logger.info("leave_decision event=%s %s", event, safe)


def _key(*parts: Any) -> str:
    return ":".join(str(p) for p in parts)


class ExecutionService:
    def __init__(self, repository: Optional[LeaveRepository] = None) -> None:
        self.repository = repository or get_leave_repository()
        self.ledger = BalanceLedgerService(self.repository)

    def _existing_snapshot(self, key: str) -> Optional[dict[str, Any]]:
        row = self.repository.get_idempotency(key)
        if row is None:
            return None
        result = dict(row.result_snapshot)
        result["idempotent_replay"] = True
        return result

    def _write_request(self, session: Session, values: dict[str, Any]):
        from app.models.leave import LeaveRequest

        existing = session.scalars(
            select(LeaveRequest).where(LeaveRequest.idempotency_key == values["idempotency_key"])
        ).first()
        if existing is not None:
            return existing
        row = LeaveRequest(**values)
        session.add(row)
        session.flush()
        return row

    def _record_decision(self, session: Session, values: dict[str, Any]) -> None:
        from app.models.leave import LeaveDecisionRecord

        existing = session.scalars(
            select(LeaveDecisionRecord).where(
                LeaveDecisionRecord.idempotency_key == values["idempotency_key"]
            )
        ).first()
        if existing is None:
            session.add(LeaveDecisionRecord(**values))

    def _snapshot(self, session: Session, key: str, scope: str, result: dict[str, Any]) -> dict[str, Any]:
        from app.models.leave import LeaveIdempotency

        if session.get(LeaveIdempotency, key) is None:
            session.add(
                LeaveIdempotency(key=key, scope=scope, result_snapshot=result)
            )
        return result

    def _enqueue(
        self,
        session: Session,
        event_type: str,
        payload: dict[str, Any],
        event_id: Optional[str] = None,
    ) -> None:
        self.repository.enqueue_outbox(event_type, payload, session, event_id=event_id)

    def simulate(self, decision_level: str, explanation: str, data: dict[str, Any]) -> dict[str, Any]:
        """Return a decision without any production write."""
        return {
            "result": "simulated",
            "decision_level": decision_level,
            "explanation": explanation,
            "simulated": True,
            "data": data,
        }

    def shadow_decision(
        self,
        *,
        employee_id: str,
        type_code: str,
        decision_level: str,
        explanation: str,
        policy: PolicyValidation,
        idempotency_key: str,
        weights_version: Optional[str] = None,
        prompt_version: Optional[str] = None,
        model: Optional[str] = None,
        llm_status: Optional[str] = None,
    ) -> dict[str, Any]:
        """Persist only a proposed decision for later human comparison.

        No leave request, ledger entry, reservation, or notification is
        created. The record is immutable and identified by idempotency key.
        """
        replay = self._existing_snapshot(idempotency_key)
        if replay is not None:
            return replay
        from app.models.leave import LeaveDecisionRecord

        decision_id = f"dec_{uuid.uuid4().hex[:16]}"
        result = {
            "result": "shadow",
            "decision_level": decision_level,
            "decision_id": decision_id,
            "explanation": explanation,
            "shadow": True,
        }
        with self.repository.session_scope() as session:
            existing = session.scalars(
                select(LeaveDecisionRecord).where(
                    LeaveDecisionRecord.idempotency_key == idempotency_key
                )
            ).first()
            if existing is None:
                session.add(
                    LeaveDecisionRecord(
                        id=decision_id,
                        request_id=f"shadow_{uuid.uuid4().hex[:12]}",
                        level=f"shadow:{decision_level}",
                        explanation=explanation,
                        policy_version=policy.policy_version_id,
                        weights_version=weights_version,
                        prompt_version=prompt_version,
                        model=model,
                        llm_status=llm_status,
                        validator_result={"shadow": True},
                        actor="agent_02_exec",
                        idempotency_key=idempotency_key,
                    )
                )
            self.repository.append_audit(
                "leave_decision",
                decision_id,
                "SHADOW_DECISION",
                "agent_02_exec",
                {"policy_version": policy.policy_version_id, "level": decision_level},
                session,
            )
            self._snapshot(session, idempotency_key, "shadow", result)
        return result

    def approve(
        self,
        *,
        employee_id: str,
        type_code: str,
        start: date,
        end: date,
        working_days: float,
        policy: PolicyValidation,
        explanation: str,
        decision_level: str,
        conversation_id: Optional[str],
        idempotency_key: str,
        actor: str,
        weights_version: Optional[str] = None,
        prompt_version: Optional[str] = None,
        model: Optional[str] = None,
        llm_status: Optional[str] = None,
        selected_candidate_id: Optional[str] = None,
        validator_result: Optional[dict[str, Any]] = None,
        employee_email: Optional[str] = None,
        manager_email: Optional[str] = None,
        config: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        replay = self._existing_snapshot(idempotency_key)
        if replay is not None:
            return replay
        config = config or get_leave_config()
        if not config["autonomous_writes_allowed"]:
            return self.simulate(decision_level, explanation, {"reason": "autonomy disabled"})

        request_id = f"req_{uuid.uuid4().hex[:16]}"
        decision_id = f"dec_{uuid.uuid4().hex[:16]}"
        result: dict[str, Any] = {}
        with self.repository.session_scope() as session:
            # Re-validate inside the transaction against locked state.
            balance = self.ledger.snapshot(employee_id, type_code, session, lock=True)
            if balance["available"] + 1e-9 < working_days:
                raise ValueError("Balance changed before commit; approval rejected")
            request = self._write_request(
                session,
                {
                    "request_id": request_id,
                    "employee_id": employee_id,
                    "type_code": type_code,
                    "start_date": start,
                    "end_date": end,
                    "working_days": working_days,
                    "status": "APPROVED",
                    "policy_version_id": policy.policy_version_id,
                    "conversation_id": conversation_id,
                    "idempotency_key": idempotency_key,
                },
            )
            self.ledger.reserve(
                session,
                employee_id,
                type_code,
                working_days,
                _key(idempotency_key, "RESERVE"),
                request_id,
            )
            self._record_decision(
                session,
                {
                    "id": decision_id,
                    "request_id": request_id,
                    "level": decision_level,
                    "candidate_id": selected_candidate_id,
                    "explanation": explanation,
                    "policy_version": policy.policy_version_id,
                    "weights_version": weights_version,
                    "prompt_version": prompt_version,
                    "model": model,
                    "llm_status": llm_status,
                    "validator_result": validator_result,
                    "actor": actor,
                    "idempotency_key": _key(idempotency_key, "decision"),
                },
            )
            self.repository.append_audit(
                "leave_request",
                request_id,
                "APPROVED",
                actor,
                {
                    "policy_version": policy.policy_version_id,
                    "decision_level": decision_level,
                    "working_days": working_days,
                    "conversation_id": conversation_id,
                },
                session,
            )
            self._enqueue(
                session,
                "leave_request.approved",
                {
                    "request_id": request_id,
                    "employee_id": employee_id,
                    "employee_email": employee_email,
                    "manager_email": manager_email,
                    "start_date": str(start),
                    "end_date": str(end),
                    "explanation": explanation,
                },
                event_id=f"evt_{uuid.uuid4().hex}",
            )
            result = {
                "result": "success",
                "decision_level": decision_level,
                "request_id": request_id,
                "decision_id": decision_id,
                "status": "APPROVED",
                "explanation": explanation,
                "policy_version": policy.policy_version_id,
                "working_days": working_days,
                "balance": self.ledger.snapshot(employee_id, type_code, session),
            }
            self._snapshot(session, idempotency_key, "approval", result)
        _log_decision(
            "approved",
            request_id=request_id,
            decision_level=decision_level,
            policy_version=policy.policy_version_id,
            llm_status=llm_status or "none",
            worker=actor,
        )
        return result

    def reject(
        self,
        *,
        employee_id: str,
        type_code: str,
        start: date,
        end: date,
        reason: str,
        policy: PolicyValidation,
        conversation_id: Optional[str],
        idempotency_key: str,
        actor: str,
        employee_email: Optional[str] = None,
    ) -> dict[str, Any]:
        replay = self._existing_snapshot(idempotency_key)
        if replay is not None:
            return replay
        request_id = f"req_{uuid.uuid4().hex[:16]}"
        result: dict[str, Any] = {}
        with self.repository.session_scope() as session:
            self._write_request(
                session,
                {
                    "request_id": request_id,
                    "employee_id": employee_id,
                    "type_code": type_code,
                    "start_date": start,
                    "end_date": end,
                    "working_days": 0.0,
                    "status": "REJECTED",
                    "policy_version_id": policy.policy_version_id,
                    "conversation_id": conversation_id,
                    "reason": reason,
                    "idempotency_key": idempotency_key,
                },
            )
            self._record_decision(
                session,
                {
                    "id": f"dec_{uuid.uuid4().hex[:16]}",
                    "request_id": request_id,
                    "level": "rejected",
                    "explanation": reason,
                    "policy_version": policy.policy_version_id,
                    "actor": actor,
                    "idempotency_key": _key(idempotency_key, "decision"),
                },
            )
            self.repository.append_audit(
                "leave_request", request_id, "REJECTED", actor, {"reason": reason}, session
            )
            self._enqueue(
                session,
                "leave_request.rejected",
                {
                    "request_id": request_id,
                    "employee_id": employee_id,
                    "employee_email": employee_email,
                    "reason": reason,
                },
                event_id=f"evt_{uuid.uuid4().hex}",
            )
            result = {
                "result": "rejected",
                "request_id": request_id,
                "status": "REJECTED",
                "explanation": reason,
                "policy_version": policy.policy_version_id,
            }
            self._snapshot(session, idempotency_key, "rejection", result)
        return result

    def human_review(
        self,
        *,
        employee_id: str,
        type_code: str,
        start: date,
        end: date,
        reason: str,
        policy: PolicyValidation,
        conversation_id: Optional[str],
        idempotency_key: str,
        actor: str,
        evidence: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        replay = self._existing_snapshot(idempotency_key)
        if replay is not None:
            return replay
        request_id = f"req_{uuid.uuid4().hex[:16]}"
        result: dict[str, Any] = {}
        with self.repository.session_scope() as session:
            self._write_request(
                session,
                {
                    "request_id": request_id,
                    "employee_id": employee_id,
                    "type_code": type_code,
                    "start_date": start,
                    "end_date": end,
                    "working_days": 0.0,
                    "status": "HUMAN_REVIEW",
                    "policy_version_id": policy.policy_version_id,
                    "conversation_id": conversation_id,
                    "reason": reason,
                    "idempotency_key": idempotency_key,
                },
            )
            self._record_decision(
                session,
                {
                    "id": f"dec_{uuid.uuid4().hex[:16]}",
                    "request_id": request_id,
                    "level": "human_review",
                    "explanation": reason,
                    "policy_version": policy.policy_version_id,
                    "validator_result": evidence or {},
                    "actor": actor,
                    "idempotency_key": _key(idempotency_key, "decision"),
                },
            )
            self.repository.append_audit(
                "leave_request", request_id, "HUMAN_REVIEW_CREATED", actor, evidence or {}, session
            )
            self._enqueue(
                session,
                "leave_request.human_review",
                {"request_id": request_id, "employee_id": employee_id, "reason": reason},
                event_id=f"evt_{uuid.uuid4().hex}",
            )
            result = {
                "result": "human_review",
                "request_id": request_id,
                "status": "HUMAN_REVIEW",
                "explanation": reason,
            }
            self._snapshot(session, idempotency_key, "human_review", result)
        return result

    def propose_alternative(
        self,
        *,
        request_id: str,
        alternative_date: date,
        explanation: str,
        actor: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        replay = self._existing_snapshot(idempotency_key)
        if replay is not None:
            return replay
        result: dict[str, Any] = {}
        with self.repository.session_scope() as session:
            request = session.get(
                __import__("app.models.leave", fromlist=["LeaveRequest"]).LeaveRequest,
                request_id,
            )
            if request is not None:
                request.status = "ALTERNATIVE_PROPOSED"
            self.repository.append_audit(
                "leave_request",
                request_id,
                "ALTERNATIVE_PROPOSED",
                actor,
                {"alternative_date": str(alternative_date), "explanation": explanation},
                session,
            )
            self._enqueue(
                session,
                "leave_request.alternative_proposed",
                {
                    "request_id": request_id,
                    "employee_id": request.employee_id if request else None,
                    "alternative_date": str(alternative_date),
                    "explanation": explanation,
                },
                event_id=f"evt_{uuid.uuid4().hex}",
            )
            result = {
                "result": "alternative_proposed",
                "request_id": request_id,
                "status": "ALTERNATIVE_PROPOSED",
                "alternative_date": str(alternative_date),
                "explanation": explanation,
            }
            self._snapshot(session, idempotency_key, "alternative", result)
        return result

    def cancel(
        self,
        *,
        request_id: str,
        actor: str,
        reason: str,
        idempotency_key: str,
        today: Optional[date] = None,
    ) -> dict[str, Any]:
        replay = self._existing_snapshot(idempotency_key)
        if replay is not None:
            return replay
        cancellation_id = f"can_{uuid.uuid4().hex[:16]}"
        result: dict[str, Any] = {}
        today = today or datetime.now(timezone.utc).date()
        with self.repository.session_scope() as session:
            from app.models.leave import LeaveRequest

            request = session.get(LeaveRequest, request_id)
            if request is None:
                raise ValueError("Leave request not found")
            if request.status in {"COMPLETED", "REJECTED", "CANCELLED"}:
                self.repository.save_idempotency_result(
                    idempotency_key,
                    "cancellation",
                    {"result": "cancellation_rejected", "reason": "request is terminal"},
                )
                return {"result": "cancellation_rejected", "reason": "request is terminal"}
            used_days = 0.0
            if request.status == "IN_PROGRESS":
                used_days = WorkCalendarService().duration(
                    request.start_date, min(today, request.end_date)
                )
            unused_days = max(0.0, float(request.working_days) - used_days)
            status = "CANCEL_COMPLETED"
            cancellation = self.repository.create_cancellation(
                {
                    "cancellation_id": cancellation_id,
                    "request_id": request_id,
                    "status": status,
                    "unused_days": unused_days,
                    "reason": reason,
                    "actor": actor,
                    "idempotency_key": idempotency_key,
                }
            )
            if unused_days > 0:
                self.ledger.release(
                    session,
                    request.employee_id,
                    request.type_code,
                    unused_days,
                    _key(idempotency_key, "RELEASE"),
                    request_id,
                )
            if request.status == "APPROVED":
                request.status = "CANCELLED"
            self.repository.append_audit(
                "leave_request",
                request_id,
                "CANCELLED",
                actor,
                {"unused_days": unused_days, "used_days": used_days},
                session,
            )
            self._enqueue(
                session,
                "leave_request.cancelled",
                {"request_id": request_id, "cancellation_id": cancellation_id},
                event_id=f"evt_{uuid.uuid4().hex}",
            )
            result = {
                "result": "cancellation_completed",
                "cancellation_id": cancellation_id,
                "request_id": request_id,
                "unused_days_released": unused_days,
                "used_days_preserved": used_days,
            }
            self._snapshot(session, idempotency_key, "cancellation", result)
        return result

    def modify_request(
        self,
        *,
        request_id: str,
        new_start: date,
        new_end: date,
        policy: PolicyValidation,
        working_days: float,
        actor: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Modify an approved request by releasing and re-reserving in one txn."""
        replay = self._existing_snapshot(idempotency_key)
        if replay is not None:
            return replay
        result: dict[str, Any] = {}
        with self.repository.session_scope() as session:
            from app.models.leave import LeaveRequest

            request = session.get(LeaveRequest, request_id)
            if request is None:
                raise ValueError("Leave request not found")
            if request.status not in {"APPROVED", "IN_PROGRESS"}:
                raise ValueError("Only approved/in-progress requests can be modified")
            if request.working_days > 0:
                self.ledger.release(
                    session,
                    request.employee_id,
                    request.type_code,
                    float(request.working_days),
                    _key(idempotency_key, "RELEASE"),
                    request_id,
                )
            self.ledger.reserve(
                session,
                request.employee_id,
                request.type_code,
                working_days,
                _key(idempotency_key, "RESERVE"),
                request_id,
            )
            request.start_date = new_start
            request.end_date = new_end
            request.working_days = working_days
            request.policy_version_id = policy.policy_version_id
            self.repository.append_audit(
                "leave_request",
                request_id,
                "MODIFIED",
                actor,
                {"start_date": str(new_start), "end_date": str(new_end)},
                session,
            )
            self._enqueue(
                session,
                "leave_request.modified",
                {"request_id": request_id, "start_date": str(new_start), "end_date": str(new_end)},
                event_id=f"evt_{uuid.uuid4().hex}",
            )
            result = {
                "result": "modified",
                "request_id": request_id,
                "status": request.status,
                "start_date": str(new_start),
                "end_date": str(new_end),
                "working_days": working_days,
            }
            self._snapshot(session, idempotency_key, "modification", result)
        return result

    def appeal(
        self,
        *,
        request_id: str,
        actor: str,
        reason: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        replay = self._existing_snapshot(idempotency_key)
        if replay is not None:
            return replay
        appeal_id = f"app_{uuid.uuid4().hex[:16]}"
        result: dict[str, Any] = {}
        with self.repository.session_scope() as session:
            original = session.scalars(
                select(__import__("app.models.leave", fromlist=["LeaveDecisionRecord"]).LeaveDecisionRecord)
                .where(
                    __import__("app.models.leave", fromlist=["LeaveDecisionRecord"]).LeaveDecisionRecord.request_id
                    == request_id
                )
                .order_by(
                    __import__("app.models.leave", fromlist=["LeaveDecisionRecord"]).LeaveDecisionRecord.created_at.desc()
                )
            ).first()
            self.repository.create_appeal(
                {
                    "appeal_id": appeal_id,
                    "request_id": request_id,
                    "actor": actor,
                    "reason": reason,
                    "original_decision_id": original.id if original else None,
                    "idempotency_key": idempotency_key,
                }
            )
            self.repository.append_audit(
                "leave_request", request_id, "APPEAL_SUBMITTED", actor, {"appeal_id": appeal_id}, session
            )
            self._enqueue(
                session,
                "leave_request.appeal",
                {"appeal_id": appeal_id, "request_id": request_id},
                event_id=f"evt_{uuid.uuid4().hex}",
            )
            result = {"result": "appeal_submitted", "appeal_id": appeal_id, "request_id": request_id}
            self._snapshot(session, idempotency_key, "appeal", result)
        return result

    def decide_appeal(
        self,
        *,
        appeal_id: str,
        reviewer: str,
        decision: str,
        reason: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        replay = self._existing_snapshot(idempotency_key)
        if replay is not None:
            return replay
        result: dict[str, Any] = {}
        with self.repository.session_scope() as session:
            from app.models.leave import LeaveAppeal, LeaveRequest

            appeal = session.get(LeaveAppeal, appeal_id)
            if appeal is None:
                raise ValueError("Appeal not found")
            if appeal.status not in {"APPEAL_SUBMITTED", "APPEAL_UNDER_REVIEW"}:
                return {"result": "appeal_closed", "appeal_id": appeal_id}
            request = session.get(LeaveRequest, appeal.request_id)
            if decision == "approve" and request is not None:
                policy = PolicyValidation(
                    True,
                    "human_override",
                    "Authorized human override.",
                    request.policy_version_id,
                    float(request.working_days),
                )
                if request.status in {"REJECTED", "HUMAN_REVIEW", "APPEAL_SUBMITTED"}:
                    self.ledger.reserve(
                        session,
                        request.employee_id,
                        request.type_code,
                        float(request.working_days),
                        _key(idempotency_key, "RESERVE"),
                        request.request_id,
                    )
                    request.status = "APPROVED"
                self.repository.add_approval_history(
                    {
                        "request_id": request.request_id,
                        "actor": reviewer,
                        "decision": "approve",
                        "reason": reason,
                        "policy_version": request.policy_version_id,
                    }
                )
            else:
                self.repository.add_approval_history(
                    {
                        "request_id": appeal.request_id,
                        "actor": reviewer,
                        "decision": decision,
                        "reason": reason,
                        "policy_version": request.policy_version_id if request else None,
                    }
                )
            appeal.status = "APPEAL_CLOSED" if decision == "reject" else "OVERRIDE_APPROVED"
            appeal.reviewer = reviewer
            appeal.decision = decision
            self.repository.append_audit(
                "leave_appeal", appeal_id, "HUMAN_DECISION", reviewer, {"decision": decision}, session
            )
            self._enqueue(
                session,
                "leave_request.appeal_decided",
                {"appeal_id": appeal_id, "request_id": appeal.request_id, "decision": decision},
                event_id=f"evt_{uuid.uuid4().hex}",
            )
            result = {"result": "appeal_decided", "appeal_id": appeal_id, "decision": decision}
            self._snapshot(session, idempotency_key, "appeal_decision", result)
        return result

    def set_autonomy(self, mode: str, actor: str, kill_switch: Optional[str] = None) -> dict[str, Any]:
        from app.agents.agent_02.config import VALID_MODES

        if mode not in VALID_MODES:
            raise ValueError("Invalid autonomy mode")
        self.repository.set_config("autonomy_mode", mode, actor)
        if kill_switch is not None:
            if kill_switch not in {"on", "off"}:
                raise ValueError("Invalid kill switch value")
            self.repository.set_config("autonomy_kill_switch", kill_switch, actor)
        self.repository.append_audit("runtime_config", "autonomy", "CONFIG_UPDATED", actor, {"mode": mode})
        return {
            "result": "autonomy_updated",
            "autonomy_mode": mode,
            "kill_switch": kill_switch or self.repository.get_config("autonomy_kill_switch", "off"),
        }

    def transition_dates(self, today: Optional[date] = None) -> dict[str, Any]:
        """Idempotent scheduled transition APPROVED→IN_PROGRESS→COMPLETED."""
        today = today or datetime.now(timezone.utc).date()
        started = 0
        completed = 0
        with self.repository.session_scope() as session:
            from app.models.leave import LeaveRequest

            for request in session.scalars(
                select(LeaveRequest).where(LeaveRequest.status.in_(["APPROVED", "IN_PROGRESS"]))
            ).all():
                key = _key("transition", request.request_id)
                if request.status == "APPROVED" and request.start_date <= today:
                    self.ledger.consume(
                        session,
                        request.employee_id,
                        request.type_code,
                        float(request.working_days),
                        _key(key, "CONSUME"),
                        request.request_id,
                    )
                    request.status = "IN_PROGRESS"
                    started += 1
                elif request.status == "IN_PROGRESS" and request.end_date < today:
                    request.status = "COMPLETED"
                    completed += 1
                else:
                    continue
                self.repository.append_audit(
                    "leave_request", request.request_id, request.status, "system_scheduler", {}, session
                )
        return {"result": "transitions_applied", "started": started, "completed": completed}
