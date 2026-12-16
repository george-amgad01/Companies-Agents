# Agent 06 — Meeting Intelligence & Employee Task Management Design

**Agent ID:** `agent_06` · **Status:** pending_configuration

## 1. Task and Objective
Analyze meeting transcripts and convert extracted action items into independent employee tasks that can be notified, tracked, and monitored.

## 2. Sensors and Actuators

### Inputs (Sensors)
- Meeting transcript.
- Employee name-to-email mapping.
- Extracted meeting decisions and action items.
- Employee task status updates and comments.

### Actions (Actuators)
- Generate meeting analysis using Kilo Gateway.
- Create employee tasks through the central orchestrator.
- Send task notifications through SMTP.
- Update task statuses and comments.
- Provide task statistics.

## 3. Environment Properties
- Partially observable: the agent only receives the supplied transcript and task information.
- Dynamic: employees can update task statuses over time.
- Sequential: meeting analysis is followed by task creation and tracking.
- Multi-user: administrators and employees interact with tasks.
- Potentially nondeterministic: email delivery and external service responses may fail.

## 4. Agent Type
Specialized Meeting Intelligence Agent. Formal classification remains subject to the project owner's agent-type framework.

## 5. Control Style
Hybrid workflow:
- LLM-based meeting analysis through Kilo Gateway.
- Rule-based validation and task creation.
- Event-driven task status updates through the API.

## 6. Single-Agent or Multi-Agent
Single integrated agent (`agent_06`) with two functional stages:
1. Meeting Analysis.
2. Employee Communication and Task Tracking.

These are functional stages, not separate agents.

## 7. Communication
- Receives requests through the central orchestrator.
- Uses structured output to pass action items to task creation.
- Sends employee notifications through SMTP.
- Exposes task information through the existing task API.

## 8. Reasoning and Components
1. Input validation.
2. Meeting transcript analysis.
3. Decision and action item extraction.
4. Employee identification.
5. Task creation.
6. Email notification.
7. Status and comment tracking.
8. Administrative statistics.

## 9. Memory
Current task storage uses the orchestrator's in-memory task store. Persistent storage is a future integration requirement.

## 10. RAG
No RAG functionality is currently required or implemented.

## 11. Tool Definitions
- Kilo Gateway client for meeting analysis.
- `send_task_email` for employee notifications.
- Existing orchestrator task-management methods.

## 12. Input and Output Schemas

### Input
- `transcript`: required string.
- `employee_emails`: optional mapping of employee names to email addresses.

### Meeting Analysis Output
- `summary`
- `decisions`
- `action_items`

### Employee Task Data
- Task ID.
- Parent meeting task ID.
- Task title.
- Employee name and email.
- Deadline.
- Evidence and confidence.
- Employee status.
- Comment.
- Notification status.
- Task history.

## 13. Autonomy Boundaries
- Extract only information supported by the transcript.
- Do not invent employees, deadlines, or commitments.
- Do not claim an email was sent unless SMTP confirms success.
- Do not fabricate task completion.
- Do not bypass the central orchestrator.

## 14. Human Approval Rules
- Employee assignment depends on extracted meeting information and available email mapping.
- Employees review and update their assigned tasks.
- Administrative oversight remains available.
- Authorization rules must be implemented before production use.

## 15. Security Considerations
- SMTP credentials must be stored in environment variables.
- Employee task access must be restricted to authorized users.
- Administrative statistics must require appropriate authorization.
- Input validation must be applied to task updates.
- Secrets must never be hardcoded.

## 16. Reliability and Recovery
- Report Kilo Gateway failures.
- Record email notification success or failure.
- Preserve task history.
- Persistent storage and retry handling remain future requirements.

## 17. Evaluation Criteria
- Accuracy of extracted decisions and action items.
- Correct employee association.
- Successful task creation.
- Email notification delivery.
- Correct status tracking.
- Accuracy of administrative statistics.

## 18. Implementation Status
Core schemas, meeting analysis code, task creation logic, email helper, task API, and unit tests are present.

Remaining work includes persistent storage, authorization, frontend integration, external service configuration, and acceptance testing.

## 19. Dependencies
- BaseAgent.
- CentralOrchestrator.
- AgentRegistry.
- LangGraph.
- Kilo Gateway.
- SMTP.
- Existing task API.

## 20. Known Limitations
- Kilo Gateway is not configured.
- SMTP credentials are not configured.
- Task storage is in-memory.
- Employee authorization is not implemented.
- Frontend integration is pending.

## 21. Implementation Direction
Complete and verify all integrations before changing `implementation_status` from `pending_configuration` to `ready`.