from apscheduler.schedulers.blocking import BlockingScheduler

from app.orchestration.orchestrator import get_orchestrator


def check_overdue_tasks():

    print("Checking overdue employee tasks...", flush=True)

    try:
        orchestrator = get_orchestrator()

        result = orchestrator.send_due_task_reminders()

        print("Reminder result:", result, flush=True)

    except Exception as exc:
        print("Reminder check failed:", exc, flush=True)


if __name__ == "__main__":

    scheduler = BlockingScheduler(timezone="UTC")

    scheduler.add_job(
        check_overdue_tasks,
        trigger="interval",
        hours=24,
        id="employee_task_reminders",
        replace_existing=True,
        max_instances=1,
        coalesce=True,
    )

    print("Automatic Reminder Scheduler started.", flush=True)

    try:
        scheduler.start()

    except (KeyboardInterrupt, SystemExit):
        print("Scheduler stopped.")