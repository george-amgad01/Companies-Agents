# Agent 02 — Leave Policy & Configuration Reference

This file describes **how to configure** Agent 02. It deliberately contains **no
company entitlement numbers**. Every operative value must be approved by HR/Legal
and entered by an authorized admin — never hard-coded in source.

## 1. Where configuration lives

| Layer | Location | Who |
|---|---|---|
| Schema | `backend/app/models/leave.py`, Alembic migration `25310052880e_initial_leave_domain.py` | engineering |
| Business rules | `leave_policies` table (effective-dated; see `policy.py`) | HR (via `/api/agents/leave/policies` or seeding script) |
| Conflict weights | conflict weights table (see `conflict.py`) | HR |
| Autonomy mode & kill switch | `leave_system_config` / service config | platform admin |
| SMTP / DB / Gateway | environment variables (see below) | platform admin |

## 2. Environment variables (backend)

| Variable | Purpose | Default / example |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy URL for Postgres in prod | `postgresql+psycopg2://…` |
| `LEAVE_DATABASE_URL` | Optional dedicated leave DB | falls back to `DATABASE_URL` |
| `AUTH_MODE` | `development` or `production` | must be `production` outside local dev |
| `SECRET_KEY` | HMAC signing for tokens / Flask sessions | set in prod |
| `PSEUDO_ACTOR_SECRET` | Signs agent-internal tokens | set in prod |
| `LEAVE_DEFAULT_POLICY_ID` | Policy row to use if request doesn't pin one | optional |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` | Outbox delivery | required for email |
| `KILO_GATEWAY_*` | LLM gateway for conflict explanation (optional) | see platform docs |

Local development uses `AUTH_MODE=development` with `X-Dev-*` headers. **Never set
this in production.**

## 3. Policy model (all fields effective-dated)

`leave_policies(policy_key, leave_type, max_days_per_year, max_carryover_days,
min_service_days, notice_days, carryover_enabled, accrual_rule, effective_from,
effective_to, approved_by, approved_at)`.

Resolution rule (`policy.py`): given `(employee, leave_type, on_date)` pick the
row whose window covers `on_date` and whose `approved_at IS NOT NULL`. If none,
the request is **not approved** and routes to `HUMAN_REVIEW` — fail-closed.

## 4. Conflict settings

Weights for submission-time, fairness (team usage), and flexibility; both must
sum contextually and are applied only inside a conflict group. Values are
versioned so past decisions remain reproducible (`weights_version`,
`policy_version` are stamped onto every `leave_decision_records` row).

## 5. Seeding (without inventing law)

Use a dedicated seed script that inserts **placeholder** rows marked
`approved_by = 'PENDING_HR_APPROVAL'` (which the resolver treats as *not
approved*). HR then replaces them via the API. No defaults imply eligibility.

## 6. Changing a policy safely

1. Insert a new row with a later `effective_from`.
2. Never edit an approval in place; supersede it.
3. Existing requests keep the `policy_version` stamped at decision time.
4. Run `alembic upgrade head` before deploying new policy columns.
