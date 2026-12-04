# Company Agent Platform — Product Concept

**Document type:** Product concept and direction
**Audience:** Architects, developers, product managers, and AI coding agents
**Status:** Concept refinement. Business responsibilities of the six agents remain **owner-defined** and are not invented here.

> This document explains *what the product is for* in a way that stands on its own. It does not replace the technical architecture, the per-agent specifications, or the project brief (`PROJECT_IDEAS_AND_SCENARIOS.md`). Where the brief is authoritative, this document defers to it.

---

## 5.1 Product Vision

### What the platform is
Company Agent is **one shared operating and automation platform** for small and medium-sized enterprises. It helps a company (1) understand how work is actually performed, (2) turn suitable repetitive work into controlled, policy-aware, verified workflows, (3) coordinate work across departments, and (4) confirm that records and actions were genuinely completed.

It is **not** a chatbot, not a set of six independent department assistants, and not a fully autonomous decision-maker. It is an orchestrated system in which six specialist agents operate behind a single central orchestrator and shared governance.

### Problems it aims to solve
SMEs lose time and accuracy to manual, cross-system coordination: reading messages, finding the right record, checking policy, chasing approvals, re-entering data, following up, and reconciling outcomes. The cost is delay, forgotten follow-ups, inconsistent decisions, duplicated entry, and management attention diverted to routine chasing.

### Why businesses might need it
- Managers spend time chasing status instead of making decisions.
- Repetitive requests (leave, invoices, complaints, onboarding) recur daily.
- Policies live in documents/spreadsheets and are applied inconsistently.
- Systems (email, HR, finance, CRM, inventory) do not talk to each other.
- There is little verifiable evidence that a requested action actually happened.

### Why six specialized agents in one platform
A single general assistant cannot be simultaneously authoritative on HR rules, invoice matching, complaint handling, and IT support while respecting least-privilege and tenant isolation. Six bounded specialists, each with its own schema, tools, permissions, and escalation rules, keep authority narrow and auditable — while the shared orchestrator gives one consistent task lifecycle, one registry, one policy boundary, and one audit trail. The value is **integration plus bounded authority**, not six chatbots.

### How the platform creates value
It converts ad-hoc human coordination into explicit, traceable workflows that: retrieve authorized data, apply versioned rules deterministically, use AI only where language/uncertainty demands it, request human approval for consequential actions, verify the persisted result, and measure time/error/coordination reduced.

### How agents work together
Agents do not chat freely. The orchestrator routes tasks and, where a real business dependency exists, sequences or delegates between agents using structured messages that reference shared business records. Each important write is verified against the authoritative system, not against the acting agent's self-report.

### What makes it different from independent chatbots
One orchestrator, one registry, one policy/permission model, one audit trail, deterministic verification of real records, and explicit human-approval gates. Chatbots produce text; this platform produces *verified changes to business records* (or an honest `pending_configuration` / exception when it cannot).

> **Honesty constraint:** The platform must not claim capabilities it has not demonstrated. In the current foundation, the six agents are placeholders and no business workflow is implemented.

## 5.2 Target Users

### Confirmed target segment
Small and medium-sized enterprises with enough operational complexity to suffer manual coordination but without large automation teams.

### Potential business environments / departments
HR, finance/accounts-payable, procurement, customer service, sales, operations/inventory, IT support, and general management.

### Confirmed vs. potential vs. assumption

| Classification | Items |
|---|---|
| **Confirmed (from brief)** | SME segment; buyers are owners/GMs/ops or finance managers; daily users are employees, HR, finance, procurement, support, sales, IT, managers |
| **Potential** | Specific departments/industries; which of the 30 candidate workflows apply |
| **Assumption requiring validation** | Exact first customer, their systems (HRIS/ERP/CRM/email), approval hierarchy, country-specific rules, data readiness |

## 5.3 Business Problems and Opportunities

Derived from the 30-opportunity catalogue in `PROJECT_IDEAS_AND_SCENARIOS.md` (candidate, not committed):

- **Repetitive tasks:** invoice entry, leave checks, complaint triage, onboarding checklists, expense categorization.
- **Time-consuming processes:** cross-system data gathering, report assembly, three-way matching.
- **Coordination problems:** approvals scattered across queues; handoffs without ownership; supplier delays.
- **Information management:** policy/SOP discovery; contract dates; document expiry.
- **Decision support:** prioritization queues with evidence; risk briefings; renewal risk.
- **Agent collaboration:** email → invoice; complaint → quality/refund; meeting → procurement; onboarding across HR/IT/finance.
- **Human approval:** payments, refunds, supplier bank changes, contract signature, access revocation, employment decisions.

> These are **proposals**, not confirmed features. The six agents' responsibilities are **not** invented here. Mapping of opportunities to the six slots requires owner input.

## 5.4 Product Scope

### Core platform capabilities
- Company/tenant context and identity.
- Workflow registry and task lifecycle.
- Central orchestration (LangGraph) with dispatch, status, history.
- Six-slot agent registry + `BaseAgent` contract.
- Shared Kilo Gateway LLM access.
- Structured task submission/result API + frontend.
- Governance hooks: permissions, approval gates, verification, audit (interfaces now; enforcement later).

### Shared orchestrator responsibilities
Receive, validate, identify agent, check registration/availability, enforce permissions, prepare context, dispatch, collect structured results, manage status, handle retries/failures, return structured responses, record history.

### Specialized agent responsibilities
Each agent owns a bounded business capability, its own schemas/tools/permissions, and its own escalation rules — **defined by owner specification**.

### Shared platform services
Config, logging, exceptions, Kilo Gateway client, (future) repositories, memory, RAG, policy engine, verifier.

### User-facing capabilities
Dashboard, six-agent overview, orchestrator console, (planned) agent detail, approvals center, request portal, workflow monitor.

### External integrations
Email/calendar, HRIS, ERP, CRM, accounting, procurement, inventory, ticketing, document stores — **adapters only**, honest configured/unconfigured states.

### Explicit non-goals
- No invented business rules, policies, approval limits, or legal requirements.
- No autonomous high-impact actions without approval.
- No direct model-provider calls from agents.
- No second orchestrator; no frontend framework.
- No fabricated success or demo data in a live environment.

### Outside initial MVP
Full 30-workflow catalogue; production auth/multi-tenant enforcement; RAG/memory maturity; all external connectors; cross-module optimization.

## 5.5 Product Improvement Recommendations

Each item lists the problem it solves and why it belongs. **Essential** = needed for a coherent foundation; **Optional** = future.

### Essential
1. **Repository abstraction for tasks** — solves multi-worker in-memory inconsistency; belongs because the orchestrator must be the single source of task truth. (Feasibility high; complexity medium.)
2. **Real permission hook** — solves "declared but unenforced" permissions; belongs because least-privilege is a core safety rule.
3. **Startup registry consistency check** — solves silent slot/class divergence; belongs because the registry is the platform's backbone.
4. **Agent detail view** — solves missing per-agent visibility required by the brief.
5. **`nginx.conf` + working compose** — solves a deployment-blocking gap.
6. **Per-agent input-schema enforcement** — solves malformed input reaching business logic.

### Optional (future)
7. LangChain chat-model wrapper over Kilo client (makes the stack claim real; low urgency).
8. Redis-backed caching/queue (only when a concrete need appears).
9. RAG over pgvector (only for document-knowledge workflows).
10. Cross-agent workflow templates (only after ≥2 agents exist and a real dependency is proven).

### Recommendation discipline
Every recommendation above is traceable to a verified gap in `PROJECT_REVIEW_AND_GAP_ANALYSIS.md`. No recommendation invents agent responsibilities or business rules.

---

## Summary

Company Agent = **one governed platform** where six bounded specialists execute verified business workflows behind a single orchestrator. The concept is sound and the foundation is real; the decisive missing input is the **project owner's definition of the six agents**. Until that arrives, the correct behavior is an honest `pending_configuration`, which the platform already produces.