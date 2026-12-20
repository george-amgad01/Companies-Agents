"""Conflict engine unit tests: feasibility, scoring, tie-break, validation."""

from datetime import date, datetime, timezone
from types import SimpleNamespace

from app.agents.agent_02.conflict import ConflictResolutionEngine
from app.agents.agent_02.schemas import CandidateView
from tests.leave_fixtures import seeded_repository


def _request(rid, emp, start, end, submitted_at):
    return SimpleNamespace(
        request_id=rid,
        employee_id=emp,
        type_code="annual",
        start_date=date.fromisoformat(start),
        end_date=date.fromisoformat(end),
        submitted_at=datetime.fromisoformat(submitted_at),
        status="DECISION_PENDING",
    )


def test_feasible_allocations_respect_capacity():
    engine = ConflictResolutionEngine()
    requests = [
        _request("r1", "emp-1", "2030-01-07", "2030-01-08", "2030-01-01T09:00:00+00:00"),
        _request("r2", "emp-2", "2030-01-07", "2030-01-08", "2030-01-01T09:05:00+00:00"),
        _request("r3", "emp-3", "2030-01-09", "2030-01-10", "2030-01-01T09:10:00+00:00"),
    ]
    allocations = engine.feasible_allocations(requests, capacity_per_day=1)
    assert allocations
    for allocation in allocations:
        assert len(allocation["request_ids"]) <= 2
        assert "r1" not in allocation["request_ids"] or "r2" not in allocation["request_ids"]


def test_no_feasible_allocation_when_capacity_zero():
    engine = ConflictResolutionEngine()
    requests = [_request("r1", "emp-1", "2030-01-07", "2030-01-07", "2030-01-01T09:00:00+00:00")]
    assert engine.feasible_allocations(requests, 0) == []


def test_ranking_is_reproducible_with_tie_break():
    engine = ConflictResolutionEngine()
    requests = [
        _request("r2", "emp-2", "2030-01-07", "2030-01-08", "2030-01-01T09:00:00+00:00"),
        _request("r1", "emp-1", "2030-01-07", "2030-01-08", "2030-01-01T09:00:00+00:00"),
    ]
    allocations = engine.feasible_allocations(requests, 1)
    first = engine.rank(allocations)
    second = engine.rank(list(reversed(allocations)))
    assert [a["request_ids"] for a in first] == [a["request_ids"] for a in second]


def test_selection_validation_rejects_unknown_candidate():
    candidates = [
        CandidateView(
            candidate_id="cand_1",
            employee_ref="employee_1",
            requested_start="2030-01-07",
            requested_end="2030-01-08",
            deterministic_score=0.9,
        )
    ]
    assert ConflictResolutionEngine.validate_selection("cand_1", candidates)
    assert not ConflictResolutionEngine.validate_selection("cand_99", candidates)


def test_fairness_uses_aggregated_consumption(tmp_path):
    from app.agents.agent_02.ledger import BalanceLedgerService

    repo = seeded_repository(tmp_path / "conflict.db")
    with repo.session_scope() as session:
        BalanceLedgerService(repo).reserve(
            session, "emp-1", "annual", 5.0, "test:reserve", "req-x"
        )
        BalanceLedgerService(repo).consume(
            session, "emp-1", "annual", 5.0, "test:consume", "req-x"
        )
    engine = ConflictResolutionEngine(repo)
    assert engine._fairness_score("emp-1", "annual") < engine._fairness_score(
        "emp-2", "annual"
    )
