/* Per-agent presentation copy.
   IMPORTANT: Business responsibilities, use cases and detailed workflows are
   PENDING the project owner's six agent specifications (master prompt §13).
   The text below is deliberately marked TBD and must not be read as a
   confirmed specification. Identity (name, id, route) comes from the backend
   catalog, never from this file. */

export const AGENT_PROFILES = {
  email: {
    purpose:
      "Reads incoming email, summarises it, classifies its priority and ranks the inbox so the most consequential messages surface first.",
    responsibilities: [
      "Summarise subject, sender, main topic, key points and important dates",
      "Extract deadlines, requested actions and whether a reply is needed",
      "Classify every email as CRITICAL, HIGH, MEDIUM or LOW with an explanation",
      "Rank the inbox by priority, then nearest deadline, then recency",
      "Store each analysis so it can be reviewed and reprocessed",
    ],
    useCases: [
      "Spot an urgent outage or a same-day deadline before it is missed",
      "Separate real requests from newsletters and announcements",
      "Track deadlines and required actions across the inbox",
      "Review why an email was ranked the way it was",
    ],
    outOfScope: [
      "Sending, deleting, archiving or modifying real email",
      "Inventing deadlines, actions or senders that are not in the email",
      "Direct model-provider calls (Kilo Gateway only)",
      "Bypassing the central orchestrator",
    ],
    workflow: [
      "Emails are imported through the Email Agent API (or POST /api/tasks with agent_id agent_01).",
      "Kilo Gateway analyses each email; when it is not configured the deterministic engine runs and the record says which engine was used.",
      "The summary, deadlines, required action, priority, explanation and confidence are validated and stored.",
      "All processed emails are ranked and shown on this page with priority filters and full detail.",
    ],
  },
  vacation_requests: {
    purpose:
      "Autonomous AI Leave Management Agent. Understands leave requests in natural language, validates effective company policy, authoritative balances and team coverage, resolves eligible conflicts within configured limits, and executes only validated and authorized decisions.",
    responsibilities: [
      "Extract leave requests from employee messages and ask for missing information",
      "Validate effective leave policy, eligibility, dates and balances (LLM never decides these)",
      "Calculate working days with the configured work calendar and holidays",
      "Detect coverage conflicts and resolve them within configured constraints",
      "Reserve/consume leave through an append-only, transactional ledger",
      "Create cancellation, appeal, alternative-date and human-review flows",
      "Notify employees and HR through a durable outbox",
    ],
    useCases: [
      "Submit a leave request in natural language and get a policy-validated decision",
      "See leave balance, request history and decision explanations",
      "Respond to proposed alternative dates",
      "Appeal a decision or hand a case to HR",
      "HR review queue, policy configuration and autonomy kill switch",
    ],
    outOfScope: [
      "Inventing company policy, entitlements or statutory rules",
      "Direct model-provider calls outside Kilo Gateway",
      "Bypassing the central orchestrator and its authorization checks",
      "Unvalidated or unauthorized execution of any leave decision",
    ],
    workflow: [
      "Task submitted via the central orchestrator with agent_id agent_02 (authenticated principal required).",
      "Deterministic services validate policy, balance, work calendar and coverage; the LLM only extracts fields and picks among feasible conflict allocations.",
      "A deterministic validator + authorization guard must pass before any write.",
      "Execution is transactional (ledger + reservation + audit + outbox); outcomes are persisted and shown on this page.",
    ],
  },
  customer_complaints: {
    purpose:
      "Customer Complaints specialist. Purpose pending project owner specification (candidate family: complaint intelligence & resolution — NOT confirmed).",
    responsibilities: ["TBD — Project Owner Input Required"],
    useCases: ["TBD — Project Owner Input Required"],
    outOfScope: [
      "Inventing compensation or refund policy",
      "Direct model-provider calls",
      "Bypassing the central orchestrator",
      "Fabricating resolutions",
    ],
    workflow: [
      "Task submitted via the central orchestrator with agent_id agent_03.",
      "Orchestrator validates and routes to the Customer Complaints agent node.",
      "Agent executes (currently returns pending_configuration).",
      "Structured result is stored and shown on this page.",
    ],
  },
  cv_role: {
    purpose:
      "CV & Role specialist. Purpose pending project owner specification. Do not assume meaning beyond the supplied spec.",
    responsibilities: ["TBD — Project Owner Input Required"],
    useCases: ["TBD — Project Owner Input Required"],
    outOfScope: [
      "Inventing recruitment or role rules",
      "Direct model-provider calls",
      "Bypassing the central orchestrator",
      "Fabricating decisions",
    ],
    workflow: [
      "Task submitted via the central orchestrator with agent_id agent_04.",
      "Orchestrator validates and routes to the CV & Role agent node.",
      "Agent executes (currently returns pending_configuration).",
      "Structured result is stored and shown on this page.",
    ],
  },
  new_employee: {
    purpose:
      "New Employee specialist. Purpose pending project owner specification (candidate family: onboarding coordination — NOT confirmed).",
    responsibilities: ["TBD — Project Owner Input Required"],
    useCases: ["TBD — Project Owner Input Required"],
    outOfScope: [
      "Inventing onboarding or access rules",
      "Direct model-provider calls",
      "Bypassing the central orchestrator",
      "Fabricating completion",
    ],
    workflow: [
      "Task submitted via the central orchestrator with agent_id agent_05.",
      "Orchestrator validates and routes to the New Employee agent node.",
      "Agent executes (currently returns pending_configuration).",
      "Structured result is stored and shown on this page.",
    ],
  },
  meeting: {
    purpose:
      "Meeting specialist. Purpose pending project owner specification (candidate family: meeting intelligence & follow-up — NOT confirmed).",
    responsibilities: ["TBD — Project Owner Input Required"],
    useCases: ["TBD — Project Owner Input Required"],
    outOfScope: [
      "Inferring commitments from ambiguous speech",
      "Direct model-provider calls",
      "Bypassing the central orchestrator",
      "Fabricating action items",
    ],
    workflow: [
      "Task submitted via the central orchestrator with agent_id agent_06.",
      "Orchestrator validates and routes to the Meeting agent node.",
      "Agent executes (currently returns pending_configuration).",
      "Structured result is stored and shown on this page.",
    ],
  },
};

export function getProfile(directory) {
  return (
    AGENT_PROFILES[directory] || {
      purpose: "Purpose pending project owner specification.",
      responsibilities: ["TBD — Project Owner Input Required"],
      useCases: ["TBD — Project Owner Input Required"],
      outOfScope: ["Bypassing the central orchestrator", "Fabricating results"],
      workflow: [
        "Task submitted via the central orchestrator.",
        "Orchestrator routes to the agent node.",
        "Agent executes and returns a structured result.",
      ],
    }
  );
}