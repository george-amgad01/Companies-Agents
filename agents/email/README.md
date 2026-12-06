# Email — Agent README

> **Status:** `ready` — implemented, tested and connected to the dashboard.
> **Internal ID:** `agent_01` · **Route:** `/agents/email` · **Code:** `backend/app/agents/agent_01/`

## 1. Agent Name and Overview
The Email agent reads incoming email, summarises it and ranks the inbox by priority so the messages that actually need attention surface first. It is one of six specialists behind the single central orchestrator.

- Agent type: **TBD** — the owner agent-type framework is still pending; nothing was invented here.

## 2. Main Purpose
Turn an inbox into a prioritised, explained list: every email gets a summary, its deadlines and required action, a CRITICAL/HIGH/MEDIUM/LOW classification with the evidence behind it, and a rank.

## 3. Business Problem It Solves
People lose time triaging mail and miss real deadlines inside noise. Keyword rules ("urgent") make it worse. This agent extracts evidence (deadline proximity, requested action, sender role, business impact) and ranks accordingly.

## 4. Main Responsibilities
1. **Summarisation** — subject, sender, main topic, short summary, main points, important dates, required action, whether a reply is needed. English and Arabic.
2. **Priority classification** — CRITICAL / HIGH / MEDIUM / LOW with an explanation, a score and a confidence value.
3. **Ranking** — priority first, then the nearest deadline, then recency.
4. **Persistence** — every analysis is stored and can be read back or reprocessed.

## 5. Outside Scope
- Sending, deleting, archiving or modifying real email. Import only.
- Inventing deadlines, actions or senders that are not in the email.
- Direct model-provider calls (Kilo Gateway only) or a competing orchestrator.

## 6. How Priority Is Decided
Weighted evidence, not keywords:

| Evidence | Effect |
|---|---|
| Nearest deadline (≤1 day, ≤3, ≤7, ≤14, ≤30, overdue) | +34 … +32, tapering to +2 |
| Explicit action requested | +14 (+8 for an RSVP) |
| Reply or confirmation expected | +4 |
| Sender role (executive / manager / client / automated) | +16 / +12 / +8 / −14 |
| Business-impact terms (outage, invoice, contract, legal…) | +10 (two or more) or +6 |
| Time-pressure wording | +6, or +2 when nothing corroborates it |
| Newsletter / promotion | −22, capped to LOW |
| Announcement / FYI | −14 |
| Meeting or scheduling | +10, capped at MEDIUM unless same-day or business impact |

Thresholds: CRITICAL ≥ 75, HIGH ≥ 52, MEDIUM ≥ 28, else LOW. A bare "urgent" is recorded and explicitly discounted; the explanation says so.

## 7. Input
`POST /api/agents/email/emails` with one email, a list, or `{"emails": [...]}`:

```json
{"sender": "manager@company.com", "sender_name": "Sara Adel (HR Manager)",
 "subject": "Contract signature needed",
 "body": "Please sign the contract by tomorrow 4 PM so payroll is not delayed.",
 "message_id": "<optional-provider-id>", "received_at": "2026-12-06T09:00:00Z"}
```

`sender` is required, plus a `subject` or a `body`. Duplicates are rejected by a stable key (`message_id`, else a content fingerprint).

## 8. Output
Stored per email: summary, main topic, key points, deadlines (text + resolved date + days remaining), required action, reply-required flag, priority level, score, explanation, signals, confidence, language, engine, LLM status, processing status and rank.

## 9. Workflow
1. Email imported (API, orchestrator action, or the dashboard's import panel).
2. Kilo Gateway analyses it with a strict JSON contract (validated with Pydantic; one repair retry).
3. If Kilo Gateway is not configured or fails, the deterministic engine runs and the record is labelled `engine: heuristic` with `llm_status` saying why. Nothing is invented.
4. The analysis is persisted, all emails are re-ranked, and the dashboard shows the result.

## 10. Agent Architecture
`backend/app/agents/agent_01/`:
`agent.py` (BaseAgent contract + actions) · `service.py` (workflow) · `analyzer.py` (deterministic engine) · `llm.py` (Kilo Gateway + JSON validation) · `prompts.py` · `deadlines.py` · `priority.py` · `text.py` · `schemas.py` · `samples.py` · `tools.py`.
Storage: `backend/app/models/email.py` + `backend/app/repositories/email_repository.py`.
API: `backend/app/api/routes/email_agent.py`. Dashboard: `frontend/src/js/components/email-agent-dashboard.js`.

## 11. Orchestrator Integration
Registered through `BaseAgent` (`agent_id="agent_01"`), loaded by `app.agents.load_agent_implementations()`. Actions: `status, stats, list_ranked, get_email, import_emails, process_email, reprocess_email, process_pending, analyze_email, load_samples`.

## 12. Testing
`backend/tests/unit/test_email_*.py` and `backend/tests/integration/test_email_agent_api.py` cover summarisation, deadline extraction, priority classification and ranking, empty content, duplicates, persistence, API responses, LLM failure handling and the dashboard contract.

## 13. Known Limitations
- No email provider is connected: emails are imported, never fetched, sent or deleted.
- The LLM path is only exercised with a stubbed gateway in tests; a live Kilo Gateway call needs credentials.
- Priority is heuristic (deterministic engine) or model-based (Kilo Gateway); it is an aid, not an authority.
