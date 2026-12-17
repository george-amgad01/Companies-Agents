# Agent 03 — Agent Concept

**Agent ID:** `agent_03` · **Slot:** 3 of 6 · **Status:** ready (Phase 1 deterministic implementation)
**Source of truth:** `agents/customer_complaints/README.md` and `backend/app/agents/agent_03/`.

> `agent_type` remains **TBD — pending owner framework**.

## 1. Agent Name and Overview
`agent_03` (**Customer Complaints**) — deterministic specialist for complaint intake, classification, priority assessment, department routing, status lifecycle tracking, and human-gated escalation recommendations.

## 2. Original Idea and Intended Purpose
Provide traceable, customizable complaint triage and lifecycle tracking under human governance without inventing compensation policies or exposing customer PII.

## 3. Problem Being Solved
Inconsistent manual complaint prioritization, unverified routing across teams, missed safety/legal urgency in calm messages, and untracked escalation approvals.

## 4. Target Users
Customer support operators, department leads, and human escalation reviewers.

## 5. Business Value
Consistent, explainable triage (`category_reason`, `priority_reason`, `department_reason`), enforced status transitions, and explicit human approval audit records.

## 6. Main Responsibilities
Validate complaint payloads; normalize Arabic/English text; apply customizable `ComplaintsConfig` rules; detect abusive language without echoing it; neutralize prompt-injection phrases; check same-contact duplicate hints via HMAC-SHA256; manage status transitions and human escalation approvals.

## 7. Responsibilities Explicitly Outside Scope
Inventing refund/compensation rules or limits; self-approving escalations; file byte processing; direct provider/LLM calls; competing orchestration; fabricated success.

## 8. Expected Inputs
`Agent03Input` JSON (`action`: `submit` | `transition_status` | `record_approval`) — see `backend/app/agents/agent_03/schemas.py`.

## 9. Expected Outputs
Structured `Agent03Output` JSON with classification, priority + reason, department + reason, suggested next action, lifecycle status, escalation flag, approval record, and status history. Does not echo `message`, `customer_name`, `customer_contact`, `subject`, or `attachments`.

## 10. Example Real-World Scenarios
Delayed delivery routed to `logistics_and_fulfillment`; calm safety report (`smoke` / `spark`) flagged `urgent` + `pending_approval` until a human records `approved`/`rejected`; ambiguous complaint routed to `other` at `medium` priority with `needs_human_review=True`.

## 11. Typical Workflow
Submit → validate → route via LangGraph → `Agent03.execute()` → store in temporary in-memory store → return structured output (plus `transition_status` / `record_approval` follow-ups).

## 12. Required Information and Data
Complaint channel, message text, optional subject/attachments metadata/ISO date, optional customer name/contact (never logged or returned), and customizable `ComplaintsConfig`.

## 13. Potential Tools and Integrations
Deterministic tools in `backend/app/agents/agent_03/tools.py`; future PostgreSQL repository and optional Kilo Gateway support (not used in Phase 1).

## 14. Interactions with Other Agents
None assigned.

## 15. Interaction with the Orchestrator
Via `BaseAgent` + slot `agent_03`, imported in `graph_builder.py`, with per-agent sensitive keys redacted in `orchestrator.py`.

## 16. Human Involvement
Escalations are only recommended by `agent_03`; a human reviewer (`approved_by`, `decision`, `note`) must approve or reject before a `pending_approval` complaint moves forward. Ambiguous complaints are flagged `needs_human_review=True`. Reviewer `note` is free text retained in `status_history` for audit and must not contain customer personal data.

## 17. Potential Risks and Limitations
- Temporary in-memory `_COMPLAINT_STORE` (resets on restart, single-process only until PostgreSQL exists).
- `approved_by` is recorded, not authenticated, until platform login exists.
- No API authentication in the foundation release (`check_permissions` is a no-op).
- **Redaction scope:** In stored task records (`GET /api/tasks/{id}`), `orchestrator.py` redacts `message`, `customer_name`, `customer_contact`, `subject`, and `attachments` for `agent_03` (`input`, `metadata`, `history`), and `Agent03Output` omits them. What is **not** redacted: `complaint_id`, `task_id`, `channel`, `received_date`, `approved_by`/`actor`, classification/routing fields, and free-text reviewer `note` (must not contain customer PII).

## 18. Expected Performance Indicators
Explainable routing accuracy, zero self-approvals, and verified per-agent redaction of complaint inputs alongside auditability of classification and lifecycle fields.

## 19. Assumptions
Foundation orchestrator and `BaseAgent` contract remain stable; company policies are supplied via `ComplaintsConfig`.

## 20. Unresolved Questions
Owner `agent_type` classification; PostgreSQL schema/migration schedule; platform auth timeline; future Kilo Gateway policy.

## 21. Suggested Implementation Direction
Phase 1 deterministic implementation complete; next phase connects PostgreSQL repositories and authenticated human approval.
