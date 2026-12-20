"""Concurrency and duplicate-execution tests for Agent 02.

These run on SQLite (single-process). They validate invariants (no
over-reservation, single-effect idempotency) but are NOT proof of
PostgreSQL row-lock behaviour; that remains a PostgreSQL-specific check
to be performed in the target deployment (see runbook).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest

from app.agents.agent_02.ledger import BalanceLedgerService
from tests.leave_fixtures import future_dates, seeded_repository


def test_duplicate_idempotency_key_executes_once(tmp_path):
    repo = seeded_repository(tmp_path / "dup.db")
    from app.agents.agent_02.execution import ExecutionService
    from app.agents.agent_02.policy import PolicyEngine

    start, end = future_dates(30)
    policy = PolicyEngine(repo).validate(
        repo.get_employee("emp-1"), "annual",
        date.fromisoformat(start), date.fromisoformat(end),
    )
    assert policy.ok
    executor = ExecutionService(repo)
    results = [
        executor.approve(
            employee_id="emp-1",
            type_code="annual",
            start=date.fromisoformat(start),
            end=date.fromisoformat(end),
            working_days=policy.working_days,
            policy=policy,
            explanation="concurrent test",
            decision_level="autonomous_approval",
            conversation_id="dup",
            idempotency_key="same-key-1",
            actor="agent_02_exec",
            config={"autonomous_writes_allowed": True, "simulation": False},
        )
        for _ in range(5)
    ]
    request_ids = {r.get("request_id") for r in results if r.get("request_id")}
    balance = repo.get_balance("emp-1", "annual")
    assert len(request_ids) == 1
    assert balance["reserved"] == policy.working_days
    assert balance["available"] == 10.0 - policy.working_days


def test_concurrent_reserve_cannot_oversubscribe(tmp_path):
    repo = seeded_repository(tmp_path / "race.db")
    service = BalanceLedgerService(repo)
    results: list[str] = []

    def attempt(i: int) -> None:
        try:
            with repo.session_scope() as session:
                service.reserve(
                    session, "emp-1", "annual", 4.0, f"race-{i}", f"req-{i}"
                )
            results.append("ok")
        except Exception:
            results.append("rejected")

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(attempt, range(4)))

    balance = repo.get_balance("emp-1", "annual")
    assert balance["reserved"] <= 10.0
    assert balance["available"] >= 0.0
    assert results.count("ok") <= 2


def test_outbox_claim_is_exclusive(tmp_path):
    repo = seeded_repository(tmp_path / "claim.db")
    with repo.session_scope() as session:
        repo.enqueue_outbox(
            "leave_request.approved",
            {"request_id": "req-x"},
            session,
            event_id="evt-exclusive",
        )
    first = repo.claim_outbox("worker-a", limit=1, lease_seconds=60)
    second = repo.claim_outbox("worker-b", limit=1, lease_seconds=60)
    assert len(first) == 1
    assert first[0].event_id == "evt-exclusive"
    assert second == []
