"""Outbox claim/lease/retry tests."""

from datetime import datetime, timedelta, timezone

from app.services.leave_outbox_worker import run_once
from tests.leave_fixtures import seeded_repository


def test_outbox_created_and_claimed(tmp_path):
    repo = seeded_repository(tmp_path / "outbox.db")
    with repo.session_scope() as session:
        repo.enqueue_outbox(
            "leave_request.approved",
            {"request_id": "req-1", "employee_email": "emp-1@example.test"},
            session,
            event_id="evt-1",
        )
    stats = repo.outbox_stats()
    assert stats["pending"] == 1
    result = run_once(
        repo,
        sender=lambda payload: {"success": True, "message": "sent"},
        worker_id="worker-a",
    )
    assert result["delivered"] == 1
    assert repo.outbox_stats()["delivered"] == 1


def test_failed_delivery_is_retried(tmp_path):
    repo = seeded_repository(tmp_path / "outbox.db")
    with repo.session_scope() as session:
        repo.enqueue_outbox(
            "leave_request.approved", {"request_id": "req-1"}, session, event_id="evt-2"
        )
    first = run_once(
        repo,
        sender=lambda payload: {"success": False, "message": "smtp down"},
        worker_id="worker-a",
        retry_seconds=0,
    )
    assert first["failed"] == 1
    assert repo.outbox_stats()["pending"] == 1
    second = run_once(
        repo,
        sender=lambda payload: {"success": True},
        worker_id="worker-a",
    )
    assert second["delivered"] == 1


def test_lease_expiry_allows_reclaim(tmp_path):
    repo = seeded_repository(tmp_path / "outbox.db")
    with repo.session_scope() as session:
        repo.enqueue_outbox(
            "leave_request.approved", {"request_id": "req-1"}, session, event_id="evt-3"
        )
    claimed = repo.claim_outbox("dead-worker", limit=1, lease_seconds=60)
    assert claimed
    event = claimed[0]
    assert event.status == "PROCESSING"
    from app.models.leave import LeaveOutbox

    with repo.session_scope() as session:
        row = session.get(LeaveOutbox, event.id)
        row.lease_expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    reclaimed = run_once(
        repo,
        sender=lambda payload: {"success": True},
        worker_id="worker-b",
    )
    assert reclaimed["delivered"] == 1


def test_duplicate_event_id_is_deduplicated(tmp_path):
    repo = seeded_repository(tmp_path / "outbox.db")
    import pytest as _pytest
    from sqlalchemy.exc import IntegrityError

    with repo.session_scope() as session:
        repo.enqueue_outbox("leave_request.approved", {}, session, event_id="evt-dup")
    with _pytest.raises(IntegrityError):
        with repo.session_scope() as session:
            repo.enqueue_outbox("leave_request.approved", {}, session, event_id="evt-dup")
            session.flush()
    assert repo.outbox_stats()["total"] == 1
