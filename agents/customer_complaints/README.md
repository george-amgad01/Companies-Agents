# Customer Complaints — Agent README

> **Status:** `ready` (Phase 1 deterministic implementation). `agent_type` remains `TBD — pending owner framework`.

## 1. Agent Name and Overview
- **Business name:** Customer Complaints
- **Internal ID:** `agent_03`
- **Directory:** `agents/customer_complaints`
- **Frontend route:** `/agents/customer_complaints`
- **Display name:** Customer Complaints
- **Agent type:** TBD — pending owner framework

One of six specialists behind the single central orchestrator (`BaseAgent` subclass `Agent03`).

## 2. Main Purpose
Deterministic intake, validation, classification, priority detection, department routing, duplicate hinting, status lifecycle tracking, and human-gated escalation recommendation for customer complaints.

## 3. Business Problem It Solves
Reduces manual complaint triage and inconsistent routing by applying documented, customizable rules with transparent explanations while keeping escalation decisions under human control.

## 4. Target Users / Departments
Customer Support, Quality & Safety, Security & Compliance, Legal & Compliance, Billing Support, Logistics & Fulfillment, and Quality Assurance (all department names customizable via `ComplaintsConfig`).

## 5. Main Responsibilities
- Validate complaint input (`submit`, `transition_status`, `record_approval`) using Pydantic (`Agent03Input`).
- Normalize English and Arabic text (diacritics, Alef/Yaa/Taa-Marbuta, Arabic-Indic digits) and match token-aware keywords from `ComplaintsConfig`.
- Assign category, department, priority (`low`/`medium`/`high`/`urgent`), and suggested next action with explicit matched-rule explanations.
- Detect abusive language (flagging without echoing offensive words) and strip untrusted prompt-injection phrases before matching.
- Flag calm safety/security/legal complaints as `urgent` and route ambiguous complaints to `other` / `medium` with `needs_human_review=True`.
- Provide non-PII duplicate hints (`possible duplicate of <complaint_id>`) using HMAC-SHA256 `contact_hash` and token overlap.
- Enforce allowed status transitions and require recorded human approval (`approved_by`, `decision`, `note`) before advancing escalated cases; block automated self-approval.

## 6. Responsibilities Outside Scope
Inventing refund, finance, or compensation policies; approving its own escalations; processing attachment file bytes; sending complaint text to external LLMs; bypassing the central orchestrator.

## 7. Detailed Use Cases
1. Submit a new complaint (`action="submit"`, default) -> classified, prioritized, routed, and either `assigned` or `pending_approval`.
2. Advance complaint status (`action="transition_status"`) -> enforces allowed transitions (`new -> classified -> assigned -> escalated -> pending_approval -> resolved -> closed`).
3. Record human escalation decision (`action="record_approval"`) -> records `approved_by`, `decision` (`approved`/`rejected`), and `note` on `pending_approval` cases.

## 8. Expected Input
Validated by `Agent03Input` (`backend/app/agents/agent_03/schemas.py`):
- `submit`: `channel`, `message` (required, 1–10,000 chars), optional `subject`, `customer_name`, `customer_contact`, `attachments` (names/metadata only), `date` (ISO-8601).
- `transition_status`: `complaint_id`, `target_status`, optional `actor`, `note`.
- `record_approval`: `complaint_id`, `approved_by` (non-automated human identifier), `decision` (`approved`/`rejected`), optional `note`.

Note: `note` fields are free text retained in `status_history` and `approval_record` for audit; callers must not enter customer personal data in `note`.

## 9. Expected Output
Structured JSON-serializable `Agent03Output` dict containing `complaint_id`, `category`, `category_reason`, `priority`, `priority_reason`, `department`, `department_reason`, `suggested_next_action`, `status`, `escalation_required`, `escalation_reason`, `needs_human_review`, `duplicate_hint`, `approval_record`, `status_history`, `channel`, `received_date`, `language_detected`, `abusive_language_detected`, and `analysis_source="deterministic_rules"`.

`Agent03Output` does **not** include `message`, `customer_name`, `customer_contact`, `subject`, or `attachments`.

## 10. Main Workflow
1. `POST /api/tasks` with `agent_id="agent_03"`. 2. LangGraph routes to `agent_agent_03`. 3. `Agent03.execute()` validates and runs deterministic tools in `tools.py`. 4. Result retrieved via `GET /api/tasks/{task_id}`.

## 11. Agent Architecture
`BaseAgent` subclass in `backend/app/agents/agent_03/` (`schemas.py`, `tools.py`, `agent.py`), deterministic-only in Phase 1.

## 12. Required Tools and Integrations
Deterministic tools declared in `backend/app/agents/agent_03/tools.py` (`classify_and_route_complaint`, `detect_priority_and_escalation`, `find_duplicate_hint`, `transition_complaint_status`, `record_escalation_approval`). No Kilo Gateway / LLM calls are made in Phase 1.

## 13. Data Requirements
Temporary thread-safe bounded in-memory `_COMPLAINT_STORE` (max 500 by default; evicts oldest `closed` complaint only, rejects new submissions if full with no closed cases). Stores non-PII metadata, HMAC-SHA256 `contact_hash`, and normalized token fingerprints (never stores `customer_name`, raw `customer_contact`, `subject`, `attachments`, or raw `message`).

## 14. Interaction With Other Agents
None assigned.

## 15. Integration With the Central Orchestrator
Auto-registered via `BaseAgent.__init_subclass__`; imported by `graph_builder.py`; slot `agent_03` in `catalog.py` synced to `ready`; per-agent redaction configured in `orchestrator.py`.

## 16. Implementation Phases
Schemas → deterministic tools & config → `Agent03` execution → unit, orchestration & HTTP API tests → `ready`.

## 17. Detailed Development Plan
Phase 1 deterministic implementation complete; future phases will add PostgreSQL repository persistence and authenticated reviewer identity once shared platform layers are implemented.

## 18. Required Backend Modules
`backend/app/agents/agent_03/{schemas.py,tools.py,agent.py}`; shared orchestration (`graph_builder.py`, `orchestrator.py`, `catalog.py`).

## 19. Required Frontend Functionality
Page `/agents/customer_complaints` (built). Add business fields once specified.

## 20. Testing Strategy
Unit tests (`test_agent_03_schemas.py`, `test_agent_03_tools.py`, `test_agent_03_agent.py`), orchestration routing tests (`test_orchestrator_routing.py`), and HTTP API integration tests (`test_agent_03_api.py`).

## 21. Acceptance Criteria
All schema, deterministic tool, privacy/redaction, lifecycle/approval, and orchestrator API tests pass with real responses and zero fabricated data.

## 22. Current Implementation Status
Deterministic Phase 1 — **implemented and tested** (`implementation_status = "ready"`).

## 23. Known Limitations
- **Temporary in-memory store:** `_COMPLAINT_STORE` resets on restart and is not shared across multiple Gunicorn workers (until PostgreSQL repositories exist).
- **`approved_by` is not authenticated:** The human reviewer identifier is recorded as supplied until platform login/auth exists.
- **No API authentication:** `/api/*` endpoints are open in the foundation release and `check_permissions` is currently a no-op.
- **No file processing:** Attachments accept filename/metadata only.
- **No LLM/Kilo calls:** Purely deterministic in Phase 1; ambiguous cases are flagged `needs_human_review=True` rather than sent to an external LLM.
- **What is redacted vs. not redacted:** In stored task records (`GET /api/tasks/{id}`), `orchestrator.py` redacts `agent_03` keys `message`, `customer_name`, `customer_contact`, `subject`, and `attachments` inside `input`, `metadata`, and `history`, and `Agent03Output` omits them completely. What is **not** redacted: `complaint_id`, `task_id`, `channel`, `received_date`, `approved_by`/`actor`, classification/routing fields (`category`, `priority`, `department`, reasons, `status_history`), and reviewer `note` (which is free text kept for audit and must not contain customer personal data).

## 24. Pending Dependencies and Decisions
Agent-type framework (`agent_type`), PostgreSQL repositories, platform auth/login, and Kilo Gateway approval/credentials if LLM assistance is later enabled.
## Optional AI assist (`use_llm`)

When `use_llm` is `true` on a `submit` request, the agent can add a neutral
summary and a draft reply for the human reviewer through the Kilo Gateway.

- **Opt-in:** `use_llm` defaults to `false`. Nothing is sent to the gateway otherwise.
- **Advisory only:** category, priority, department, escalation and status are
  always decided by deterministic rules. The LLM never changes them.
- **Not stored:** the AI summary and draft are returned in the response only and
  are not saved in the complaint record.
- **Fallback:** if the gateway is not configured, times out, is rate limited or
  returns unusable output, the response is the normal deterministic result and
  `llm_status` explains why (`ai_summary` and `ai_draft_reply` are `null`).
- **Output fields:** `llm_status`, `ai_summary`, `ai_draft_reply`,
  `ai_advisory_notice`.

### Privacy limits

- Emails, phone numbers, links and the supplied `customer_name` are masked
  before the text is sent, and the model output is masked again.
- A name written inside the complaint text itself is **not** detected. Use
  fake data only until platform authentication and a data-handling policy exist.
- `customer_name` and `customer_contact` are never sent to the gateway.