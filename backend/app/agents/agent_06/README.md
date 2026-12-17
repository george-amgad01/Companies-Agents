# Agent 06 — Meeting Intelligence Agent

## Agent Identity
- **Agent ID:** `agent_06`
- **Name:** Meeting
- **Slot:** 6 of 6
- **Registration status:** registered
- **Implementation status:** ready
- **Available:** Yes (requires Kilo Gateway configuration for LLM analysis)

## Business Purpose
Converts meeting transcripts into structured, evidence-backed analysis and
individual employee action tasks that can be assigned, notified, tracked and
reported on.

## Responsibilities
- Analyze meeting transcripts through the Kilo Gateway (the platform's only LLM integration).
- Extract a summary, explicit decisions and action items with supporting evidence.
- Persist each analysis in the Meeting Agent's database tables.
- Create one employee task per action item through the central orchestrator.
- Send task notification and deadline-reminder emails when SMTP is configured.
- Track status transitions and employee comments; provide admin task statistics.

## Non-Responsibilities
- No invented decisions, employees, deadlines or fabricated success.
- No direct provider LLM calls (Kilo Gateway only).
- No competing orchestrator or registry — all work is dispatched centrally.
- No sending email without valid SMTP configuration.

## Expected Inputs
```json
{
  "transcript": "Ahmed will prepare the launch report by Friday.",
  "employee_emails": {"Ahmed": "ahmed@example.com"},
  "meeting_date": "2026-12-17"
}
```
`transcript` is required. `employee_emails` and `meeting_date` are optional;
relative deadlines cannot be resolved without a meeting date.

## Expected Outputs
```json
{
  "agent_id": "agent_06",
  "result": "success",
  "analysis": {"summary": "...", "decisions": [], "action_items": []},
  "meeting_id": 1,
  "meeting_saved": true,
  "provider": "kilo_gateway",
  "model": "..."
}
```
When Kilo Gateway is unconfigured the agent truthfully returns
`result: "not_configured"` and the orchestrator marks the task
`pending_configuration`.

## Workflow
Submit `POST /api/tasks` (`agent_06`) → validate → route via LangGraph →
`Agent06.execute` → persist analysis → orchestrator creates employee tasks →
send notifications when configured → employee updates status → reminders and
statistics.

## API Endpoints
- `GET /api/tasks/employee` — list employee action tasks.
- `GET /api/tasks/statistics` — admin task statistics.
- `PATCH /api/tasks/<task_id>/status` — status transition + comment.
- `POST /api/tasks/reminders/run` — run the overdue reminder check once.
- `POST /api/tasks` — response includes `action_tasks` IDs.

## Configuration (backend/.env.example)
- `KILO_GATEWAY_*` — required for transcript analysis.
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_EMAIL`, `SMTP_PASSWORD` — optional employee email.
- `MEETING_AGENT_DATABASE_URL`, `MEETING_AGENT_ALLOW_SQLITE_FALLBACK`,
  `MEETING_AGENT_SQLITE_PATH` — optional persistence overrides (defaults to `DATABASE_URL`).
- `FRONTEND_URL` — base URL used in task notification links.
- `MEETING_REMINDER_INTERVAL_HOURS` — standalone scheduler interval.

Run the reminder worker with:
```bash
python -m app.services.reminder_scheduler
```

## Development Status
Implemented: registration, schemas, LLM analysis, persistence, task creation,
notifications, reminders, status lifecycle, statistics, API and frontend.

## Known Limitations
- External Kilo Gateway credentials and SMTP delivery must be verified in the target environment.
- Authorization/authentication for employee task endpoints is not yet enforced.
- Email delivery failures are recorded in task state (`notification_status`) and retried only via a new run.
