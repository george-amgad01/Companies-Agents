# Agent 02 — Leave Policy & Configuration Reference

Updated 2026-12-20. This document describes **how to configure** Agent 02.
It contains **no company entitlement numbers**.

## 1. Configuration sources

| Concern | Location | Owner |
|---|---|---|
| Schema | `app/models/leave.py`, migrations `25310052880e` + `9f4b2a1c7d30` | engineering |
| Leave types & policies | `leave_types`, `leave_policy_versions` (effective-dated, `approved` flag) | HR |
| Coverage rules | `leave_coverage_rules` (effective-dated, `approved` flag) | HR / ops |
| Conflict weights | `leave_conflict_settings` (versioned, `approved` flag) | HR |
| Autonomy mode / kill switch | `leave_runtime_config` via `POST /api/agents/leave/autonomy/toggle` | HR admin + independent approver |
| Secrets / endpoints | process env or gitignored local env file (`APP_ENV_FILE` may point at one) | platform |

## 2. Production environment variables

| Variable | Purpose |
|---|---|
| `AUTH_MODE` | `production` for deployments (dev headers rejected) |
| `AUTH_JWKS_URL` | JWKS endpoint for asymmetric verification (recommended) |
| `AUTH_ISSUER`, `AUTH_AUDIENCE`, `AUTH_ALGORITHMS` | Token claim validation (e.g. `RS256`) |
| `AUTH_JWT_SECRET` | HS256 secret alternative when JWKS is not used |
| `AUTH_CLOCK_SKEW_SECONDS` | exp/nbf tolerance (default 30) |
| `KILO_GATEWAY_BASE_URL`, `KILO_GATEWAY_API_KEY`, `KILO_GATEWAY_MODEL` | Exclusive LLM gateway |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_EMAIL`, `SMTP_PASSWORD` | Outbox delivery |
| `LEAVE_AGENT_DATABASE_URL` | Optional dedicated DB; otherwise `DATABASE_URL` |
| `LEAVE_OUTBOX_INTERVAL_SECONDS` | Worker poll interval (default 30) |

Production startup fails closed if `AUTH_MODE=production` and neither
`AUTH_JWKS_URL` nor `AUTH_JWT_SECRET` is configured.

## 3. Policy resolution and fail-closed rule

`PolicyEngine` picks the policy for `(type, date)` where `approved = true` and
`effective_from <= date` (respecting `effective_to`). No approved policy →
`configuration_required` → human review. Expired policies are never treated as
current. Every decision records the exact `policy_version_id` used; changing a
policy never rewrites historical decisions.

## 4. Business decisions still required from HR/legal

Leave types and codes; entitlement and accrual mode (monthly vs annual-upfront);
proration/rounding; carry-over and expiry; maximum consecutive days; notice
period and retroactive rules; eligibility/tenure; weekends & holiday calendar;
half-day scope; minimum coverage per team; critical roles; conflict window;
priority-factor weights and tie-breaking; alternative-date expiry; appeal TTL
and authority; statutory minimums for the verified jurisdiction; import source
and retention policy.

## 5. Safe test fixtures

`tests/leave_fixtures.py` seeds `TEST_FIXTURE` rows into disposable SQLite
databases only. These rows are labelled and are never active in production.
Browser QA used a disposable database in `simulation` mode; no real leave was
granted and no employee was notified.

## 6. Policy version procedure

1. Insert a new version with a later `effective_from`; never edit a version in place.
2. Obtain HR approval (`approved=true`, `approved_by` set).
3. Run `alembic upgrade head` before deploying schema changes.
4. Confirm the UI (`Policy & autonomy`) shows the new version and that existing
   decisions still reference their original version.
