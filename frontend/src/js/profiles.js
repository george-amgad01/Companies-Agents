/* Per-agent presentation copy.
   IMPORTANT: Business responsibilities, use cases and detailed workflows are
   PENDING the project owner's six agent specifications (master prompt §13).
   The text below is deliberately marked TBD and must not be read as a
   confirmed specification. Identity (name, id, route) comes from the backend
   catalog, never from this file. */

export const AGENT_PROFILES = {
  email: {
    purpose:
      "Email specialist. Purpose pending project owner specification (candidate family: inbound message / email intelligence — NOT confirmed).",
    responsibilities: ["TBD — Project Owner Input Required"],
    useCases: ["TBD — Project Owner Input Required"],
    outOfScope: [
      "Inventing policies or rules",
      "Direct model-provider calls",
      "Bypassing the central orchestrator",
      "Fabricating successful results",
    ],
    workflow: [
      "Task submitted via the central orchestrator with agent_id agent_01.",
      "Orchestrator validates the request and routes to the Email agent node.",
      "Agent executes (currently returns pending_configuration).",
      "Structured result is stored and shown on this page.",
    ],
  },
  vacation_requests: {
    purpose:
      "Vacation Requests specialist. Purpose pending project owner specification (candidate family: leave / absence management — NOT confirmed).",
    responsibilities: ["TBD — Project Owner Input Required"],
    useCases: ["TBD — Project Owner Input Required"],
    outOfScope: [
      "Inventing leave entitlements or labor-law rules",
      "Direct model-provider calls",
      "Bypassing the central orchestrator",
      "Fabricating approvals",
    ],
    workflow: [
      "Task submitted via the central orchestrator with agent_id agent_02.",
      "Orchestrator validates and routes to the Vacation Requests agent node.",
      "Agent executes (currently returns pending_configuration).",
      "Structured result is stored and shown on this page.",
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