"""Agent 02 integration tests through the real platform."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from app import create_app
from app.agents.agent_02.agent import Agent02
from app.orchestration.orchestrator import CentralOrchestrator
from app.repositories.leave_repository import (
    LeaveRepository,
    reset_leave_repository,
)
from tests.leave_fixtures import dev_context, future_dates, seeded_repository


@pytest.fixture()
def repo(monkeypatch, tmp_path):
    reset_leave_repository()
    db = tmp_path / "leave_integration.db"
    monkeypatch.setenv("LEAVE_AGENT_DATABASE_URL", f"sqlite:///{db.as_posix()}")
    monkeypatch.setenv("LEAVE_AGENT_ALLOW_SQLITE_FALLBACK", "true")
    yield seeded_repository(db, mode="controlled")
    reset_leave_repository()


def _submit(repo, agent_id="agent_02", input=None, context=None):
    orch = CentralOrchestrator()
    return orch.submit_task(agent_id=agent_id, input=input or {}, context=context)


def test_autonomous_approval_through_orchestrator(repo):
    start, end = future_dates(30)
    result = _submit(
        repo,
        input={
            "action": "request",
            "leave_type": "annual",
            "start_date": start,
            "end_date": end,
            "conversation_id": "conv-approval",
        },
        context=dev_context(),
    )
    assert result["status"] == "completed"
    assert result["output"]["result"] == "success"
    request_id = result["output"]["request_id"]
    stored = repo.get_request(request_id)
    assert stored is not None
    assert stored.status == "APPROVED"
    balance = repo.get_balance("emp-1", "annual")
    assert balance["reserved"] == 2.0
    assert balance["available"] == 8.0
    assert repo.get_decision_history(request_id)
    assert repo.outbox_stats()["pending"] >= 1


def test_missing_information_returns_level_three(repo):
    result = _submit(
        repo,
        input={"action": "request", "message": "I would like some leave"},
        context=dev_context(),
    )
    assert result["status"] == "completed"
    assert result["output"]["result"] == "needs_information"
    assert result["output"]["decision_level"] == "needs_information"


def test_protected_agent_fails_closed_without_context(repo):
    start, end = future_dates(30)
    result = _submit(
        repo,
        input={
            "action": "request",
            "leave_type": "annual",
            "start_date": start,
            "end_date": end,
        },
    )
    assert result["status"] == "failed"
    assert result["output"]["error"] is True


def test_insufficient_balance_requires_information(repo):
    from app.agents.agent_02.ledger import BalanceLedgerService

    with repo.session_scope() as session:
        BalanceLedgerService(repo).reserve(
            session, "emp-1", "annual", 10.0, "consume-all", "req-other"
        )
    start, end = future_dates(30)
    result = _submit(
        repo,
        input={
            "action": "request",
            "leave_type": "annual",
            "start_date": start,
            "end_date": end,
        },
        context=dev_context(),
    )
    assert result["status"] == "completed"
    assert result["output"]["result"] == "needs_information"


def test_cancel_before_start_releases_reservation(repo):
    start, end = future_dates(30)
    approved = _submit(
        repo,
        input={
            "action": "request",
            "leave_type": "annual",
            "start_date": start,
            "end_date": end,
        },
        context=dev_context(),
    )
    request_id = approved["output"]["request_id"]
    assert repo.get_request(request_id).status == "APPROVED"
    cancelled = _submit(
        repo,
        input={"action": "cancel", "request_id": request_id, "reason": "plans changed"},
        context=dev_context(),
    )
    assert cancelled["output"]["result"] == "cancellation_completed"
    assert repo.get_request(request_id).status == "CANCELLED"
    assert repo.get_balance("emp-1", "annual")["available"] == 10.0


def test_appeal_and_override_preserve_original_decision(repo):
    start, end = future_dates(30)
    approved = _submit(
        repo,
        input={
            "action": "request",
            "leave_type": "annual",
            "start_date": start,
            "end_date": end,
        },
        context=dev_context(),
    )
    request_id = approved["output"]["request_id"]
    original_history = repo.get_decision_history(request_id)
    appeal = _submit(
        repo,
        input={"action": "appeal", "request_id": request_id, "appeal_reason": "disagree"},
        context=dev_context(),
    )
    appeal_id = appeal["output"]["data"]["appeal_id"]
    decided = _submit(
        repo,
        input={
            "action": "review_decision",
            "request_id": appeal_id,
            "decision": "reject",
            "reviewer_note": "decision upheld",
        },
        context=dev_context("hr-1", ["hr_operator"]),
    )
    assert decided["output"]["result"] == "appeal_decided"
    assert len(repo.get_decision_history(request_id)) >= len(original_history)


def test_bounded_llm_conflict_selection_is_validated(repo):
    class FakeKilo:
        def is_configured(self):
            return True

        def chat(self, **kwargs):
            return {
                "status": "success",
                "content": json.dumps(
                    {
                        "selected_candidate_id": "cand_99",
                        "explanation": "choose the best one",
                        "confidence": 0.9,
                    }
                ),
                "model": "fake-llm",
            }

    agent = Agent02(repository=repo, llm_client=FakeKilo())
    if repo.get_conflict_settings() is None:
        repo.create_conflict_settings(
            {
                "version": "v1",
                "weights": {},
                "window_minutes": 15,
                "deterministic_fallback_allowed": False,
                "approved": True,
            }
        )
    start, end = future_dates(30)
    # Two pending overlapping requests already occupy the team capacity.
    from app.models.leave import LeaveRequest

    with repo.session_scope() as session:
        for index, employee in enumerate(("emp-1", "emp-2", "mgr-1"), start=1):
            session.add(
                LeaveRequest(
                    request_id=f"pending-{index}",
                    employee_id=employee,
                    type_code="annual",
                    start_date=date.fromisoformat(start),
                    end_date=date.fromisoformat(end),
                    status="DECISION_PENDING",
                    idempotency_key=f"pending-{index}",
                )
            )
    result = agent.execute_with_context(
        {
            "action": "request",
            "leave_type": "annual",
            "start_date": start,
            "end_date": end,
        },
        dev_context("emp-3"),
    )
    # An invalid AI selection with no approved deterministic fallback must
    # escalate, never become an unvalidated approval.
    assert result["result"] == "human_review"
    assert result["decision_level"] == "human_review"


def test_api_requires_authentication_and_enforces_ownership(repo, monkeypatch):
    client = create_app().test_client()
    assert client.get("/api/agents/leave/balance").status_code == 401
    assert client.get(
        "/api/agents/leave/balance",
        headers={"X-Dev-Actor": "emp-1", "X-Dev-Roles": "employee", "X-Dev-Employee": "emp-1"},
    ).status_code == 200
    assert client.get(
        "/api/agents/leave/balance?employee_id=emp-2",
        headers={"X-Dev-Actor": "emp-1", "X-Dev-Roles": "employee", "X-Dev-Employee": "emp-1"},
    ).status_code == 403
    assert client.get(
        "/api/agents/leave/policies",
        headers={"X-Dev-Actor": "emp-1", "X-Dev-Roles": "employee", "X-Dev-Employee": "emp-1"},
    ).status_code == 403


def test_api_submit_and_retrieve(repo):
    client = create_app().test_client()
    headers = {
        "X-Dev-Actor": "emp-1",
        "X-Dev-Roles": "employee",
        "X-Dev-Employee": "emp-1",
    }
    start, end = future_dates(30)
    response = client.post(
        "/api/agents/leave/requests",
        json={"leave_type": "annual", "start_date": start, "end_date": end},
        headers=headers,
    )
    assert response.status_code == 201
    request_id = response.get_json()["task"]["output"]["request_id"]
    detail = client.get(f"/api/agents/leave/requests/{request_id}", headers=headers)
    assert detail.status_code == 200
    assert detail.get_json()["request"]["status"] == "APPROVED"
