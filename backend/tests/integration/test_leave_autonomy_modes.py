"""Autonomy-mode safety tests: simulation, off, kill switch."""

from __future__ import annotations

import pytest

from dataclasses import replace
from datetime import date

from app.agents.agent_02.agent import Agent02
from app.repositories.leave_repository import reset_leave_repository
from tests.leave_fixtures import dev_context, future_dates, seeded_repository


def _submit(repo, monkeypatch, tmp_path, mode):
    reset_leave_repository()
    monkeypatch.setenv("LEAVE_AGENT_DATABASE_URL", f"sqlite:///{(tmp_path / f'{mode}.db').as_posix()}")
    seeded_repo = seeded_repository(tmp_path / f"{mode}.db", mode=mode)
    return seeded_repo


def _agent_and_context(repo):
    return Agent02(repository=repo), dev_context()


@pytest.mark.parametrize("mode", ["simulation"])
def test_simulation_modes_do_not_write(monkeypatch, tmp_path, mode):
    repo = _submit(repo=None, monkeypatch=monkeypatch, tmp_path=tmp_path, mode=mode)
    agent, context = _agent_and_context(repo)
    start, end = future_dates(30)
    result = agent.execute_with_context(
        {
            "action": "request",
            "leave_type": "annual",
            "start_date": start,
            "end_date": end,
        },
        context,
    )
    assert result["result"] == "simulated"
    assert result["decision_level"] == "autonomous_approval"
    # Simulation must not persist a request or move the balance.
    assert repo.list_requests() == []
    assert repo.get_balance("emp-1", "annual")["reserved"] == 0.0


def test_shadow_mode_records_proposal_without_authoritative_writes(monkeypatch, tmp_path):
    repo = _submit(repo=None, monkeypatch=monkeypatch, tmp_path=tmp_path, mode="shadow")
    agent, context = _agent_and_context(repo)
    start, end = future_dates(30)
    result = agent.execute_with_context(
        {
            "action": "request",
            "leave_type": "annual",
            "start_date": start,
            "end_date": end,
        },
        context,
    )
    assert result["result"] == "shadow"
    # No authoritative leave state was touched.
    assert repo.list_requests() == []
    assert repo.get_balance("emp-1", "annual")["reserved"] == 0.0
    assert repo.outbox_stats()["total"] == 0
    # The proposal is recorded for human comparison.
    from sqlalchemy import select

    from app.models.leave import LeaveDecisionRecord

    with repo.session_scope() as session:
        rows = list(
            session.scalars(
                select(LeaveDecisionRecord).where(
                    LeaveDecisionRecord.id == result["data"]["decision_id"]
                )
            ).all()
        )
    assert len(rows) == 1
    assert rows[0].level.startswith("shadow:")


def test_off_mode_forces_human_review_without_writes(monkeypatch, tmp_path):
    repo = _submit(repo=None, monkeypatch=monkeypatch, tmp_path=tmp_path, mode="off")
    agent, context = _agent_and_context(repo)
    start, end = future_dates(30)
    result = agent.execute_with_context(
        {
            "action": "request",
            "leave_type": "annual",
            "start_date": start,
            "end_date": end,
        },
        context,
    )
    assert result["result"] == "human_review"
    assert repo.get_balance("emp-1", "annual")["reserved"] == 0.0


def test_kill_switch_forces_human_review_without_writes(monkeypatch, tmp_path):
    repo = _submit(repo=None, monkeypatch=monkeypatch, tmp_path=tmp_path, mode="controlled")
    repo.set_config("autonomy_kill_switch", "on", "test_harness")
    agent, context = _agent_and_context(repo)
    start, end = future_dates(30)
    result = agent.execute_with_context(
        {
            "action": "request",
            "leave_type": "annual",
            "start_date": start,
            "end_date": end,
        },
        context,
    )
    assert result["result"] == "human_review"
    assert repo.get_balance("emp-1", "annual")["reserved"] == 0.0
