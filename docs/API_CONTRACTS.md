# Company Agent Platform — API Contracts

**Status:** Verified 2026-12-04 against `backend/app/api/routes/*` and `backend/app/api/schemas/*`.
Base URL (dev): `http://localhost:5000`. All responses are JSON.

## 1. Endpoints

| Method | Endpoint | Purpose | Success | Errors |
|---|---|---|---|---|
| GET | `/` | Platform info + endpoint index | 200 | — |
| GET | `/api/health` | Platform health | 200 | 500 `health_check_failed` |
| GET | `/api/orchestrator/status` | Orchestrator status | 200 | 500 `orchestrator_status_failed` |
| GET | `/api/agents` | List registered agents | 200 | 500 `list_agents_failed` |
| GET | `/api/agents/{agent_id}` | Agent details | 200 | 404 `agent_not_found`, 500 |
| POST | `/api/tasks` | Submit a task | 202 | 400 `validation_error`, 404 `agent_not_found`, 500 |
| GET | `/api/tasks/{task_id}` | Task status + output | 200 | 404 `task_not_found`, 500 |
| GET | `/api/tasks` | Task history | 200 | 500 `list_tasks_failed` |
| GET | `/api/agents/email/status` | Email Agent readiness (agent, DB, LLM) | 200 | 500 |
| GET | `/api/agents/email/stats` | Email totals + per-priority counts | 200 | 500 |
| GET | `/api/agents/email/emails` | List emails (`priority`, `status`, `q`, `limit`, `ranked`) | 200 | 400 `validation_error`, 503 `database_unavailable` |
| POST | `/api/agents/email/emails` | Import email(s) | 201 | 400 `validation_error`, 503 |
| GET | `/api/agents/email/emails/{email_id}` | Email processing details | 200 | 404 `email_not_found` |
| GET | `/api/agents/email/emails/{email_id}/summary` | Stored summary | 200 | 404 |
| GET | `/api/agents/email/emails/{email_id}/priority` | Priority + explanation + confidence | 200 | 404 |
| POST | `/api/agents/email/emails/{email_id}/process` | Process / reprocess one email | 200 | 404, 400, 503 |
| POST | `/api/agents/email/process` | Process named or pending emails | 200 | 400, 503 |
| GET | `/api/agents/email/ranked` | Emails ranked by priority then deadline | 200 | 400, 503 |
| POST | `/api/agents/email/analyze` | Summarise + classify without storing | 200 | 400 |
| POST | `/api/agents/email/samples` | Import the sample email set | 200 | 503 |

## 2. Schemas

### GET /api/health → 200
```json
{"success": true, "status": "healthy", "orchestrator": "operational",
 "agents_registered": 6, "agents_ready": 0,
 "kilo_gateway": "not_configured", "database": "not_configured",
 "redis": "not_configured", "version": "1.0.0-foundation"}
```

### GET /api/agents → 200
```json
{"success": true, "count": 6, "agents": [
  {"slot_number":1,"agent_id":"agent_01","name":"Email","directory":"email","display_name":"Email",
   "route":"/agents/email","agent_type":null,"description":"…",
   "capabilities":[],"status":"registered","implementation_status":"pending_configuration",
   "registration_status":"registered","input_schema":{},"output_schema":{},
   "permission_requirements":[],"execution_interface":"orchestrator_dispatch"}]}
```

### GET /api/agents/{agent_id} → 200
`{"success": true, "agent": { …same fields as above… }}`; 404 when absent.

### POST /api/tasks
Request:
```json
{"agent_id": "agent_01", "input": {}, "metadata": {}}
```
`agent_id` (str, required); `input` (object, default `{}`); `metadata` (object, optional).
Response 202:
```json
{"success": true, "task_id": "task_xxxxxxxxxxxx", "agent_id": "agent_01",
 "status": "pending_configuration", "output": {"result":"pending_configuration","implemented":false},
 "error": null}
```

### GET /api/tasks/{task_id} → 200
```json
{"success": true, "task": {"task_id":"…","agent_id":"…","status":"…",
 "output":{…},"error":null,"created_at":"…","updated_at":"…","history":[…]}}
```

### GET /api/tasks → 200
`{"success": true, "tasks": [ …task records… ], "count": N}`

## 3. Error envelope
```json
{"success": false, "error": "<code>", "message": "<human text>", "details": {...}}
```
Codes: `validation_error` (400), `agent_not_found` (404), `task_not_found` (404), `internal_error` (500), plus route-specific 500 codes.

## 4. Task lifecycle
`submitted → validated → check_permissions → prepared → dispatched → [completed | failed | pending_configuration]`
(history array records each step).

## 5. Validation
`POST /api/tasks` validates via `TaskSubmitRequest` (Pydantic). Invalid JSON / wrong types → 400 `validation_error`. Unknown `agent_id` → 404 `agent_not_found`.

## 6. Authentication & Authorization
**None in the foundation release.** Endpoints are open. Tenant isolation and auth are planned (configuration-driven) and not yet enforced. Do not assume any auth header is required or honored.

## 7. Agent execution contract
Agents implement `BaseAgent.execute(input: dict) -> dict` and return a structured dict. The orchestrator serializes it into the task record. Placeholder agents return `result: "pending_configuration"`, `implemented: false`.

## 8. API versioning
Current endpoints are unversioned under `/api/*`. `/api/v1` is reserved for future versioned releases. Changes must remain backward-compatible (additive) to avoid breaking the frontend.

## 9. Status codes
200 OK · 202 Accepted (task submitted) · 400 Validation · 404 Not found · 500 Internal error.