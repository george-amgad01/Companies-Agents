"""Durable outbox worker for Agent 02 notifications.

Run as a standalone process (one worker per deployment, not one per Gunicorn
worker)::

    python -m app.services.leave_outbox_worker

Claims are database-backed with tokens and leases; delivery is at-least-once
with deduplication by event id in the consumer.
"""

from __future__ import annotations

import logging
import os
import uuid
from typing import Any, Callable, Optional

from apscheduler.schedulers.blocking import BlockingScheduler

from app.core.logging import configure_logging, get_logger
from app.repositories.leave_repository import LeaveRepository, get_leave_repository

logger = get_logger(__name__)


def _smtp_sender(payload: dict[str, Any]) -> dict[str, Any]:
    """Send one outbox payload using the existing SMTP integration pattern."""
    from app.agents.agent_06.tools import _send_email

    recipient = payload.get("employee_email") or payload.get("manager_email")
    if not recipient:
        return {"success": False, "message": "No recipient in outbox payload"}
    subject = f"[Leave Management] {payload.get('event_type', 'update')}"
    lines = [
        f"Request: {payload.get('request_id', 'n/a')}",
        str(payload.get("explanation") or payload.get("reason") or ""),
        f"Dates: {payload.get('start_date', 'n/a')} → {payload.get('end_date', 'n/a')}",
    ]
    return _send_email(recipient=recipient, subject=subject, body="\n".join(lines))


def run_once(
    repository: Optional[LeaveRepository] = None,
    sender: Optional[Callable[[dict[str, Any]], dict[str, Any]]] = None,
    *,
    worker_id: Optional[str] = None,
    limit: int = 20,
    lease_seconds: int = 60,
    retry_seconds: int = 60,
) -> dict[str, Any]:
    """Claim, deliver and resolve a batch of outbox events."""
    repo = repository or get_leave_repository()
    wid = worker_id or f"worker_{uuid.uuid4().hex[:8]}"
    send = sender or _smtp_sender
    delivered = 0
    failed = 0
    try:
        claimed = repo.claim_outbox(wid, limit=limit, lease_seconds=lease_seconds)
    except Exception as exc:
        logger.warning("Outbox claim failed: %s", exc)
        return {"claimed": 0, "delivered": 0, "failed": 0, "error": str(exc)}
    repo.record_worker_heartbeat(wid, len(claimed))
    for event in claimed:
        payload = dict(event.payload or {})
        payload["event_type"] = event.event_type
        try:
            result = send(payload)
            if result.get("success"):
                repo.complete_outbox(event.event_id, str(event.claim_token))
                delivered += 1
            else:
                repo.fail_outbox(
                    event.event_id,
                    str(event.claim_token),
                    str(result.get("message") or "delivery failed"),
                    retry_seconds,
                )
                failed += 1
        except Exception as exc:
            repo.fail_outbox(
                event.event_id, str(event.claim_token), str(exc), retry_seconds
            )
            failed += 1
    return {
        "claimed": len(claimed),
        "delivered": delivered,
        "failed": failed,
        "worker_id": wid,
    }


def create_scheduler(repository: Optional[LeaveRepository] = None):
    seconds = int(os.getenv("LEAVE_OUTBOX_INTERVAL_SECONDS", "30"))
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        lambda: run_once(repository),
        trigger="interval",
        seconds=max(1, seconds),
        id="leave_outbox_delivery",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    return scheduler


def main() -> None:
    configure_logging()
    logger.info("Leave Agent outbox worker started")
    try:
        create_scheduler().start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Leave Agent outbox worker stopped")


if __name__ == "__main__":
    main()
