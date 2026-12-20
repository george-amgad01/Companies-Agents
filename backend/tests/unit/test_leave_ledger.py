"""Ledger invariant tests."""

import pytest

from app.agents.agent_02.ledger import BalanceLedgerService
from app.repositories.leave_repository import LeaveRepository
from tests.leave_fixtures import seeded_repository


@pytest.fixture()
def repo(tmp_path):
    return seeded_repository(tmp_path / "ledger.db")


def test_initial_balance_from_grant(repo: LeaveRepository):
    balance = BalanceLedgerService(repo).snapshot("emp-1", "annual")
    assert balance["available"] == 10.0
    assert balance["reserved"] == 0.0


def test_reserve_release_consume_cycle(repo: LeaveRepository):
    service = BalanceLedgerService(repo)
    with repo.session_scope() as session:
        service.reserve(session, "emp-1", "annual", 3.0, "req:1:RESERVE", "req-1")
        balance = service.snapshot("emp-1", "annual", session)
        assert balance["available"] == 7.0
        assert balance["reserved"] == 3.0
        service.consume(session, "emp-1", "annual", 3.0, "req:1:CONSUME", "req-1")
        balance = service.snapshot("emp-1", "annual", session)
        assert balance["reserved"] == 0.0
        assert balance["consumed"] == 3.0
        assert balance["available"] == 7.0


def test_over_reserve_is_rejected(repo: LeaveRepository):
    service = BalanceLedgerService(repo)
    with repo.session_scope() as session:
        with pytest.raises(ValueError, match="Insufficient"):
            service.reserve(session, "emp-1", "annual", 99.0, "req:bad", "req-bad")


def test_idempotent_posting(repo: LeaveRepository):
    service = BalanceLedgerService(repo)
    with repo.session_scope() as session:
        service.reserve(session, "emp-1", "annual", 2.0, "req:1:RESERVE", "req-1")
    with repo.session_scope() as session:
        service.reserve(session, "emp-1", "annual", 2.0, "req:1:RESERVE", "req-1")
    balance = service.snapshot("emp-1", "annual")
    assert balance["reserved"] == 2.0
    assert balance["available"] == 8.0


def test_reversal_unsafe_after_consumption(repo: LeaveRepository):
    service = BalanceLedgerService(repo)
    with repo.session_scope() as session:
        service.reserve(session, "emp-2", "annual", 2.0, "req:2:RESERVE", "req-2")
        service.consume(session, "emp-2", "annual", 2.0, "req:2:CONSUME", "req-2")
    with repo.session_scope() as session:
        with pytest.raises(ValueError, match="Unsafe reversal"):
            service.safe_reversal(session, "emp-2", "annual", 2.0, "req:2:REV", "req-2")


def test_safe_reversal_before_consumption(repo: LeaveRepository):
    service = BalanceLedgerService(repo)
    with repo.session_scope() as session:
        service.reserve(session, "emp-3", "annual", 4.0, "req:3:RESERVE", "req-3")
    with repo.session_scope() as session:
        service.safe_reversal(session, "emp-3", "annual", 4.0, "req:3:REV", "req-3")
    balance = service.snapshot("emp-3", "annual")
    assert balance["available"] == 10.0
    assert balance["reserved"] == 0.0


def test_reconciliation_matches_ledger(repo: LeaveRepository):
    service = BalanceLedgerService(repo)
    with repo.session_scope() as session:
        service.reserve(session, "emp-1", "annual", 1.0, "req:4:RESERVE", "req-4")
    result = service.reconcile("emp-1", "annual")
    entries = service.entries("emp-1", "annual")
    expected = sum(e["delta_available"] for e in entries)
    assert result["available"] == expected == 9.0
