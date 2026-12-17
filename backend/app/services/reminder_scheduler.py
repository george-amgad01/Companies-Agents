"""Background scheduler for Meeting Agent task reminders.

Run as a standalone process::

    python -m app.services.reminder_scheduler

The scheduler only invokes the central orchestrator's reminder check; it does
not send email itself and does not create a second orchestrator instance.
"""

from __future__ import annotations

import os

from apscheduler.schedulers.blocking import BlockingScheduler

from app.core.logging import get_logger
from app.orchestration.orchestrator import get_orchestrator

logger = get_logger(__name__)


def check_overdue_tasks() -> dict:
    """Run a single overdue-task reminder check."""
    try:
        result = get_orchestrator().send_due_task_reminders()
        logger.info("Task reminder check completed: %s", result)
        return result
    except Exception as exc:
        logger.exception("Task reminder check failed: %s", exc)
        return {"error": str(exc)}


def create_scheduler() -> BlockingScheduler:
    """Build the reminder scheduler (interval configurable via env)."""
    hours = int(os.getenv("MEETING_REMINDER_INTERVAL_HOURS", "24"))
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        check_overdue_tasks,
        trigger="interval",
        hours=hours,
        id="employee_task_reminders",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )
    return scheduler


def main() -> None:
    scheduler = create_scheduler()
    logger.info("Automatic Meeting Agent reminder scheduler started")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Reminder scheduler stopped")


if __name__ == "__main__":
    main()
