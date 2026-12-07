# Agent 01 — Email Agent

## Agent Identity
- **Agent ID:** `agent_01`
- **Name:** Email
- **Slot:** 1 of 6
- **Registration status:** registered
- **Implementation status:** ready
- **Available:** yes

## Business Purpose
Summarise incoming email and rank it by priority so the messages that need attention are found first, with the evidence behind every decision.

## Responsibilities
- Summary: subject, sender, main topic, short summary, main points, important dates.
- Required action and whether a reply is needed.
- Priority: CRITICAL / HIGH / MEDIUM / LOW, with a score, an explanation and a confidence value.
- Ranking: priority first, then nearest deadline, then recency.
- Persistence and reprocessing of every analysis.

## Non-Responsibilities
- Sending, deleting, archiving or modifying real email.
- Inventing facts that are not in the email.
- Direct model-provider calls (Kilo Gateway only) or a competing orchestrator.

## Expected Input
```json
{"sender": "manager@company.com", "subject": "Contract signature needed",
 "body": "Please sign the contract by tomorrow 4 PM.", "message_id": "<optional>"}
```
Actions accepted by `execute()`: `status`, `stats`, `list_ranked`, `get_email`, `import_emails`, `process_email`, `reprocess_email`, `process_pending`, `analyze_email`, `load_samples`.

## Expected Output
```json
{"agent_id": "agent_01", "result": "success", "action": "process_email",
 "implemented": true,
 "data": {"email": {"email_id": "eml_…", "priority": "HIGH", "priority_explanation": "…",
                    "summary": "…", "deadlines": [ … ], "required_action": "…", "rank": 2}}}
```

## Modules
| File | Role |
|---|---|
| `agent.py` | `BaseAgent` contract, action dispatch, error reporting |
| `service.py` | import → analyse → persist → rank workflow |
| `llm.py` | Kilo Gateway call, JSON extraction, Pydantic validation, one repair retry |
| `prompts.py` | System/user prompts (English + Arabic instruction) |
| `analyzer.py` | Deterministic engine used when the model is unavailable |
| `priority.py` | Weighted priority scoring and explanation |
| `deadlines.py` | Date, relative and Arabic deadline extraction |
| `text.py` | Sentence splitting, boilerplate removal, extractive summary |
| `schemas.py` | Pydantic models (input, analysis, LLM contract, priority) |
| `samples.py` | Eight realistic sample emails |
| `tools.py` | Declared tools and the permission each needs |

## Dependencies
`backend/app/models/email.py`, `backend/app/repositories/email_repository.py`, `backend/app/api/routes/email_agent.py`, `backend/app/integrations/kilo_gateway/`, `backend/app/orchestration/*`.

## Testing
`cd backend && python -m pytest -q` — includes `tests/unit/test_email_*.py` and `tests/integration/test_email_agent_api.py`.

## Known Limitations
No email provider is connected (import only). The live Kilo Gateway path needs credentials; without them the deterministic engine runs and says so.
