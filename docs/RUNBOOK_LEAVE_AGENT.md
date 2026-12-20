# Agent 02 — Leave Management: Operations Runbook

Updated 2026-12-20. Scope: safe operation of Agent 02. No production company
policy is active; all real values must come from HR approval.

## 1. Health and readiness

| Endpoint | Meaning |
|---|---|
| `GET /api/health/live` | Process alive; no external dependency consulted |
| `GET /api/health/ready` | DB reachable, `leave_*` migrations applied, outbox readable, gateway OR simulation/shadow mode, auth configured. Returns 503 when not ready. Only booleans/aggregates — no credentials or DSNs |
| `GET /api/agents/leave/status` (HR) | Autonomy mode, kill switch, Kilo config, database dialect |
| `GET /api/agents/leave/metrics` (HR) | Requests by status, decisions by level, LLM status counts, outbox stats, worker heartbeat |
| `GET /api/agents/leave/outbox` (HR) | Outbox pending/processing/delivered counts |

## 2. Start / stop

```bash
cd backend
pip install -r requirements.txt
python -m alembic upgrade head           # must run before app start in production
flask --app app run                      # API (dev)
python -m app.services.leave_outbox_worker   # separate process; one per deployment
cd ../frontend && npm run dev            # UI
```

Docker Compose provides `backend` (Gunicorn, runs migrations on start),
`leave-worker` (single outbox worker), `frontend` and `nginx`. Do **not** run the
worker inside each Gunicorn worker.

## 3. Operating modes

| Mode | Behaviour |
|---|---|
| `simulation` (default) | Full evaluation; no authoritative write and no notification |
| `shadow` | Records a proposed decision (`shadow:*` in decision records) + audit; no request, ledger or outbox write |
| `limited` / `controlled` | Real writes, only when kill switch off **and** an approved effective policy exists |
| `off` | Escalates to human review; no autonomous writes |

Toggle with `POST /api/agents/leave/autonomy/toggle` (HR admin + independent
approver claim required). Kill switch `on` blocks new autonomous actions but
never cancels existing approvals or releases reservations.

## 4. Incidents

### Pending outbox grows
- Check worker heartbeat in `/api/agents/leave/metrics`.
- If stale, restart `leave-worker`. Rows with expired leases are re-claimable.
- Delivery is at-least-once: duplicate notifications are possible; dedupe by `event_id`.
- Never mark a row delivered manually unless the recipient confirmed delivery.

### Ledger drift
- Re-run reconciliation for `(employee_id, type_code)`; investigate before correcting.
- Never edit `leave_ledger`. Corrections are `ADJUSTMENT` rows with an authorized actor.

### Gateway unavailable
- The agent records the LLM status and escalates to human review; it never
  approves without deterministic validation. Do not disable validation to restore service.

### Approval blocked / policy readiness
- Most likely no approved effective policy row. Check `/api/agents/leave/policies` (HR).
- Only an HR-approved, effective row enables real execution.

## 5. Backup, restore, rollback (procedure — not yet drilled)

- Back up PostgreSQL with `pg_dump -Fc` on the platform's configured schedule
  (recommended: daily, 30-day retention, offsite copy); include `leave_*` tables.
- Restore into a **disposable** database with `pg_restore --clean --if-exists`,
  then run `alembic current`, `alembic upgrade head`, reconcile ledger summaries,
  and verify audit/ledger counts.
- Migration rollback: `alembic downgrade <revision>` (heartbeat revision `9f4b2a1c7d30` is safely reversible; the initial domain revision is destructive and must only be downgraded on a disposable DB).
- **This is a documented procedure, not an executed test** — no usable PostgreSQL instance was available for a restore drill.

## 6. Security notes

- Development `X-Dev-*` headers are rejected in production.
- Production requires `AUTH_JWKS_URL` (with `AUTH_ISSUER`, `AUTH_AUDIENCE`, `AUTH_ALGORITHMS`) or `AUTH_JWT_SECRET`; startup fails closed otherwise.
- Employee-level ownership is enforced server-side; frontend hiding is not security.
- LLM output is untrusted: it never calculates balances, authorizes, or writes.
- Secrets stay in `backend/.env` / process environment; never in logs or responses.
