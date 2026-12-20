"""Authoritative leave-balance ledger service.

The ledger is append-only. Every mutation is a posting with a unique
idempotency key; the derived summary is recomputed inside the same transaction.
"""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.repositories.leave_repository import LeaveRepository, get_leave_repository


class BalanceLedgerService:
    def __init__(self, repository: Optional[LeaveRepository] = None) -> None:
        self.repository = repository or get_leave_repository()

    def snapshot(
        self, employee_id: str, type_code: str, session: Optional[Session] = None, *, lock: bool = False
    ) -> dict[str, Any]:
        return self.repository.get_balance(employee_id, type_code, session, lock=lock)

    def _post(
        self,
        session: Session,
        employee_id: str,
        type_code: str,
        entry_type: str,
        days: float,
        idempotency_key: str,
        request_id: Optional[str] = None,
        actor: str = "agent_02_exec",
        metadata: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        if days < 0:
            raise ValueError("Ledger posting days must be non-negative")
        deltas = {
            "GRANT": (days, 0.0, 0.0),
            "RESERVE": (-days, days, 0.0),
            "RELEASE": (days, -days, 0.0),
            "CONSUME": (0.0, -days, days),
            "ADJUSTMENT": (days, 0.0, 0.0),
            "REVERSAL": (days, -days, 0.0),
        }
        if entry_type not in deltas:
            raise ValueError(f"Unknown ledger entry type: {entry_type}")
        available, reserved, consumed = deltas[entry_type]
        self.repository.post_ledger(
            [
                {
                    "employee_id": employee_id,
                    "type_code": type_code,
                    "entry_type": entry_type,
                    "delta_available": available,
                    "delta_reserved": reserved,
                    "delta_consumed": consumed,
                    "request_id": request_id,
                    "idempotency_key": idempotency_key,
                    "actor": actor,
                    "entry_metadata": metadata or {},
                }
            ],
            session,
        )
        return self.repository.recompute_balance(employee_id, type_code, session)

    def grant(
        self, session: Session, employee_id: str, type_code: str, days: float, key: str, actor: str = "hr_import"
    ) -> dict[str, Any]:
        return self._post(session, employee_id, type_code, "GRANT", days, key, actor=actor)

    def reserve(
        self, session: Session, employee_id: str, type_code: str, days: float, key: str, request_id: str
    ) -> dict[str, Any]:
        current = self.snapshot(employee_id, type_code, session, lock=True)
        if current["available"] + 1e-9 < days:
            raise ValueError("Insufficient available leave balance")
        return self._post(
            session, employee_id, type_code, "RESERVE", days, key, request_id=request_id
        )

    def release(
        self, session: Session, employee_id: str, type_code: str, days: float, key: str, request_id: str
    ) -> dict[str, Any]:
        current = self.snapshot(employee_id, type_code, session, lock=True)
        if current["reserved"] + 1e-9 < days:
            raise ValueError("Cannot release more days than are reserved")
        return self._post(
            session, employee_id, type_code, "RELEASE", days, key, request_id=request_id
        )

    def consume(
        self, session: Session, employee_id: str, type_code: str, days: float, key: str, request_id: str
    ) -> dict[str, Any]:
        current = self.snapshot(employee_id, type_code, session, lock=True)
        if current["reserved"] + 1e-9 < days:
            raise ValueError("Cannot consume more days than are reserved")
        return self._post(
            session, employee_id, type_code, "CONSUME", days, key, request_id=request_id
        )

    def adjust(
        self,
        session: Session,
        employee_id: str,
        type_code: str,
        days: float,
        key: str,
        actor: str,
        reason: str,
    ) -> dict[str, Any]:
        return self._post(
            session,
            employee_id,
            type_code,
            "ADJUSTMENT",
            days,
            key,
            actor=actor,
            metadata={"reason": reason},
        )

    def safe_reversal(
        self, session: Session, employee_id: str, type_code: str, days: float, key: str, request_id: str
    ) -> dict[str, Any]:
        """Reverse a reservation only if no consumption depends on it."""
        current = self.snapshot(employee_id, type_code, session, lock=True)
        if current["consumed"] > 1e-9:
            raise ValueError(
                "Unsafe reversal: consumed leave depends on this reservation; "
                "an authorized ADJUSTMENT is required"
            )
        return self._post(
            session, employee_id, type_code, "REVERSAL", days, key, request_id=request_id
        )

    def reconcile(self, employee_id: str, type_code: str) -> dict[str, Any]:
        return self.repository.reconcile(employee_id, type_code)

    def entries(self, employee_id: str, type_code: str) -> list[dict[str, Any]]:
        return self.repository.ledger_entries(employee_id, type_code)
