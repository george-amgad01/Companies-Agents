# Agent 02 — Leave Management: Operations Runbook

Scope: operating the Agent 02 worker and diagnosing incidents. No real company
policy is encoded here; all production values come from HR-approved config.

## 1. Normal operation

| Concern | Command |
|---|---|
| Apply schema migrations | `cd backend && alembic upgrade head` |
| Run API | `cd backend && flask --app app run` |
| Run notification worker | `python -m app.services.leave_outbox_worker` |
| Full backend suite | `python -m pytest -q` |
| Agent 02 slice | `python -m pytest -q -k leave` |
| Frontend build | `cd frontend && npm run build` |

The worker is a **separate process** (one per deployment). It claims pending
outbox rows with `FOR UPDATE SKIP LOCKED`, delivers via SMTP, and records
`delivered_at`. Do not run it inside a Gunicorn worker.

## 2. Health signals

| Signal | Endpoint / table | Healthy |
|---|---|---|
| API up | `GET /api/health` | `status` + worker heartbeat implied by outbox drain |
| Leave schema | `GET /api/agents/leave/status` (HR) | `database.schema_ready == true` |
| Autonomy mode | same payload `status.autonomy_mode` | `simulation` until HR approves production |
| Outbox backlog | `GET /api/agents/leave/outbox` (HR) | `pending` trending to 0 |
| Kill switch | `status.kill_switch == "on"` | Autonomous writes disabled; reads still work |

## 3. Incidents

### 3.1 Leave requests stuck in `HUMAN_REVIEW`
- Expected when: no approved policy, coverage ambiguous, LLM unavailable, or
  validation failed. This is the safe state — never bypass by setting
  `autonomy_mode` without HR sign-off.
- Triage: read `/api/agents/leave/requests/{id}/decision-history`, fix config
  (policy version, coverage rule), then re-submit.

### 3.2 Outbox not draining
1. `SELECT status, count(*) FROM leave_outbox GROUP BY 1;`
2. If `pending` grows and worker is down: restart `leave_outbox_worker`.
3. If `locked_at` rows are stale (> 5 min), the lease expired — worker retries
   automatically (rows become re-claimable). Do not manually flip `delivered`.
4. Delivery failures increment `attempts`; after 5, investigate SMTP credentials
   (`SMTP_HOST/PORT/USER/PASSWORD` or equivalent), then restart worker.

### 3.3 Kill switch engaged
- Effect: all new autonomous writes are refused; existing APPROVED reservations
  are untouched; manual HR approval path remains available.
- Recovery: HR sets `kill_switch=off` and re-enables mode explicitly. No data is lost.

### 3.4 Suspected ledger drift
- Run reconciliation (TODO: expose `/api/agents/leave/reconcile` if required by HR).
- Never hand-edit `leave_ledger`. Corrections are `ADJUSTMENT` rows written by HR.

## 4. Known limits (truthful)

- Outbox delivery is **at-least-once**; recipients may see duplicates on retry.
- Concurrency guarantees were validated on SQLite only; PostgreSQL row-lock behaviour
  must be re-verified in staging before go-live.
- No notification deduplication guarantee beyond worker lease.
