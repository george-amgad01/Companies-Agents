# Company Agent Platform — Implementation Plan

**Product:** Company Agent — Company Automation Intelligence Platform
**Target customers:** SMEs
**Status:** Foundation verified 2026-12-04. Specialized agent implementation is **blocked** on project-owner specifications (master prompt §19).
**Rule:** Planning precedes specialized agent development. Do not implement agent business logic until the six specifications are supplied and mapped to the architecture.

---

## A. Shared Platform Plan

### A.1 Current foundation status (verified)
Flask app, config, core, REST API (health/agents/orchestrator/tasks), LangGraph orchestrator, six-slot registry, BaseAgent contract, Kilo Gateway client, vanilla JS frontend, env/scripts/Docker, and 16 passing tests are implemented and verified. See `PROJECT_REVIEW_AND_GAP_ANALYSIS.md`.

### A.2 Required architectural improvements (prioritized)
| # | Improvement | Reason | Files affected | Risk | Verification |
|---|---|---|---|---|---|
| 1 | Add `nginx.conf` | Compose nginx service cannot start | `nginx.conf` | Low | `docker-compose config` |
| 2 | Task repository interface | In-memory store not multi-worker safe; future DB swap | `repositories/`, `orchestrator.py` | Medium | Unit tests w/ fake repo |
| 3 | Startup registry consistency check | Slot registry vs class registry divergence | `orchestrator.py`, `agent_registry.py` | Low | New orchestration test |
| 4 | Real `check_permissions` hook | Permissions declared, not enforced | `graph_builder.py` | Medium | Allow/deny unit tests |
| 5 | Agent detail view | Brief requires per-agent view | `frontend/src/js/agents/`, `index.html` | Low | `npm run build` |
| 6 | LangChain wrapper over Kilo client | Stack claim vs reality | `integrations/kilo_gateway/` | Low | Unit test w/ stub |
| 7 | Per-agent `input_schema` enforcement | Malformed input reaches agents | `base_agent.py`, per-agent | Low | Unit tests |
| 8 | Dedup schemas / gateway client | Maintainability | `api/schemas/`, `integrations/` | Low | Tests pass |

### A.3 Orchestrator requirements
Preserve the single orchestrator. Add (interface-first, no speculative behavior): repository-backed task store, permission hook, retries with idempotency keys, persistent workflow state, human-approval checkpoints, sequential/parallel delegation — each only when a concrete requirement exists.

### A.4 Registry requirements
Exactly six stable slots `agent_01`…`agent_06`. Each entry: stable ID, name, description, capabilities, input/output schema, registration state, implementation state, availability, permission requirements, execution interface. Keep slot registry and class registry synchronized.

### A.5 Shared interfaces
`BaseAgent` (execute/validate_input/metadata/report_error/status_report), `AgentState` (TypedDict), `KiloGatewayClient`, repository interfaces (planned), permission hook (planned).

### A.6 AI integration
All LLM calls via Kilo Gateway. Add LangChain chat wrapper only when configured. No direct provider calls in agents.

### A.7 Storage
PostgreSQL + pgvector (primary), Redis (cache/queue where justified). Migrations (Alembic) + repositories planned. Foundation uses in-memory store.

### A.8 Memory & RAG
Placeholders in `memory/`, `rag/`. RAG is not source of truth for transactional values. Memory purpose-specific; preferences never rewrite policy.

### A.9 API
Current `/api/*` endpoints (see `API_CONTRACTS.md`). Additive changes only; `/api/v1` reserved.

### A.10 Frontend
Dashboard, six-agent overview, orchestrator console (done); agent detail (planned); approvals center, request portal, workflow monitor (future).

### A.11 Security
Tenant isolation, least privilege, no secrets in logs/prompts, untrusted input, approval gates. Auth/multi-tenant enforcement planned.

### A.12 Testing
Unit + integration + orchestration (16 tests). Add repository, permission, and per-agent tests as agents land. E2E frontend→backend→orchestrator→agent→frontend.

### A.13 Deployment
Docker Compose (postgres, redis, backend/Gunicorn, frontend/Vite, nginx). Gunicorn `app:create_app()`. Nginx proxies `:80`.

---

## B. Individual Agent Plans

> The six agents now have approved identities (catalog `backend/app/agents/catalog.py`): `agent_01` Email/`email`, `agent_02` Vacation Requests/`vacation_requests`, `agent_03` Customer Complaints/`customer_complaints`, `agent_04` CV & Role/`cv_role`, `agent_05` New Employee/`new_employee`, `agent_06` Meeting/`meeting`. **Business responsibilities and agent types remain owner-defined (master prompt §13 placeholders).** Each subsection below is the *plan template* completed per slot once the owner specification arrives. No business responsibility is invented.

For each agent `agent_0N` (N = 1…6), the completed plan will contain:

1. **Original concept** — owner-supplied idea (TBD).
2. **Business requirements** — owner-supplied (TBD).
3. **Final agreed responsibilities** — TBD.
4. **Agent classification** — chosen from the owner framework (reactive / stateful / goal-based / utility / hybrid / learning) with justification (TBD).
5. **Technical architecture** — modules `agent.py`, `schemas.py`, `tools.py` (TBD).
6. **Required modules** — TBD.
7. **Tools and integrations** — name, purpose, I/O schema, permissions, failure, retry, security (TBD).
8. **Input and output schemas** — Pydantic models (TBD).
9. **Data sources** — authoritative systems (TBD).
10. **Memory requirements** — episodic/semantic/procedural (TBD).
11. **RAG requirements** — sources, citation (TBD).
12. **Orchestrator integration** — register class + slot, mark ready, implement execute (see `ORCHESTRATOR_GUIDE.md`).
13. **Other agent dependencies** — TBD.
14. **Implementation phases** — spec → schema → tools → execute → tests → ready.
15. **Testing** — unit + integration + acceptance.
16. **Acceptance criteria** — observable conditions.
17. **Risks** — TBD.
18. **Unresolved questions** — TBD.

Per-agent detail lives in `backend/app/agents/agent_0N/IMPLEMENTATION_PLAN.md` and `docs/agents/agent_0N/AGENT_CONCEPT.md`.

---

## C. Cross-Agent Integration Plan

Cross-agent behavior is **not implemented** and must not be invented. The plan defines *how* it will work when a real dependency is proven.

### C.1 Which agents must communicate
Unknown until specs are supplied. Candidate dependency *families* from the brief (illustrative, not assigned): email→invoice, complaint→quality/refund, meeting→procurement, onboarding across HR/IT/finance, contract→renewal.

### C.2 Workflows requiring multiple agents
To be defined per owner spec. Each will be a graph sub-workflow with explicit nodes/edges.

### C.3 Sequential vs. parallel
Sequential when a downstream agent needs an upstream result; parallel only when branches are independent. The current graph is single-dispatch; parallel requires a fan-out/fan-in design (planned, not implemented).

### C.4 Data passed between agents
Structured messages only: message ID, workflow/correlation ID, tenant/company ID, sender/receiver IDs, message type, referenced record IDs, structured payload, timestamp, authorization context, expected response/expiry. Pass references, not bulk sensitive records.

### C.5 Shared context
`AgentState` carries task_id, agent_id, input, output, status, history. Cross-agent context uses IDs/references; avoid a single shared blob of business data.

### C.6 Error propagation
A failed agent routes to `error_handler`; the orchestrator records the failure. Downstream agents must not run on unverified upstream output.

### C.7 Human approval
Consequential actions (payments, refunds, supplier bank changes, contract signature, access revocation, employment decisions) require approval checkpoints (planned).

### C.8 Execution tracking
Every step recorded in `history`; task record persisted (in-memory now, DB later).

### C.9 Integration testing
Add orchestration tests for each multi-agent workflow once implemented.

---

## D. Development Order

1. **Shared foundation hardening first** (A.2 items 1–4): nginx, repository interface, consistency check, permission hook. These unblock everything.
2. **Owner specifications** — obtain the six agent definitions and the agent-type framework.
3. **Map specs → architecture** — complete per-agent `AGENT_DESIGN.md` / `IMPLEMENTATION_PLAN.md`.
4. **Implement agents independently** — each agent in its own folder against the stable `BaseAgent` contract; no cross-agent dependency required to land a single agent.
5. **Persistence + real permissions + verification** — swap in-memory store for PostgreSQL, enforce permissions, add verifier.
6. **Cross-agent workflows** — only after ≥2 agents exist and a real dependency is proven.
7. **RAG + memory** — when document-knowledge workflows require them.
8. **Production security/auth/multi-tenant** — before any real customer data.

### D.1 What can be built now vs. blocked
- **Can build now:** shared foundation improvements (A.2), agent detail view, nginx, repository interface, tests.
- **Blocked:** all six agents' business logic (owner spec), Kilo-dependent behavior (credentials).

---

## E. Prioritization

Ranked by business value, technical dependency, complexity, data availability, risk, user impact:

| Priority | Item | Rationale |
|---|---|---|
| P0 | Foundation hardening (nginx, repo, consistency, permissions) | Unblocks all agents; low risk; high leverage |
| P0 | Obtain six agent specs + framework | Hard blocker for all specialized work |
| P1 | First 1–2 pilot agents (per discovery) | Highest value, clear rules, accessible data, safe approval path |
| P1 | PostgreSQL persistence + verifier | Required before real usage; multi-worker correctness |
| P2 | Agent detail view + approvals center | User-facing completeness |
| P2 | Remaining agents | Independent, lower urgency |
| P3 | Cross-agent workflows | Only after proven dependency |
| P3 | RAG/memory, advanced integrations | Data/credential dependent |
| P4 | Production auth/multi-tenant | Before real customer data |

**Reasoning:** The platform's value is realized only when agents exist, but agents cannot be built correctly without specs and a safe foundation. Therefore foundation hardening + specs are P0; the first pilot agent(s) are P1; everything else follows data/credential availability.

---

## F. Success Criteria (Foundation Release)
- Flask app runs; `/api/health` healthy. ✅ verified
- Frontend builds; connects to real backend. ✅ verified
- LangGraph graph compiles; six slots registered; routing works; placeholders truthful. ✅ verified
- 16 tests pass. ✅ verified
- Docs describe actual implementation. ✅ this pass
- Specialized agents remain `pending_configuration` until specs supplied. ✅

## G. Risks & Unresolved (TBD — Owner/Customer Input)
- Six agent identities/responsibilities; agent-type framework.
- Pilot workflow selection; customer profile/systems.
- Approval hierarchy, spending limits, autonomy.
- Country-specific labor/tax/privacy.
- Kilo Gateway exact schema.
- DB migration tooling (Alembic vs manual).