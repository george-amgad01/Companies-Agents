/* Frontend API client — Fetch-based communication with the Flask backend.
   All calls go through the central orchestrator REST API. No agent internals
   are called directly. */

const API_BASE = (() => {
  const configured = document.documentElement.dataset.apiBaseUrl;
  if (configured) return configured.replace(/\/$/, "");
  return "/api";
})();

function identityHeaders() {
  try {
    const identity = JSON.parse(localStorage.getItem("company_agent_identity") || "null");
    if (!identity || !identity.actor) return {};
    return {
      "X-Dev-Actor": identity.actor,
      "X-Dev-Roles": (identity.roles || ["employee"]).join(","),
      "X-Dev-Employee": identity.employee || identity.actor,
      "X-Dev-Team": identity.team || "",
      "X-Dev-Independent-Approver": identity.independentApprover || "",
    };
  } catch (_) {
    return {};
  }
}

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const scoped = path.startsWith("/agents/leave") || options.identity ? identityHeaders() : {};
  const headers = { "Content-Type": "application/json", ...scoped, ...options.headers };
  const res = await fetch(url, { ...options, headers });
  let body = null;
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    body = await res.json();
  } else {
    body = { message: await res.text() };
  }
  if (!res.ok) {
    const err = new Error(body?.message || `Request failed (${res.status})`);
    err.status = res.status;
    err.body = body;
    throw err;
  }
  return body;
}

export const api = {
  getHealth: () => request("/health"),
  getOrchestratorStatus: () => request("/orchestrator/status"),
  listAgents: () => request("/agents"),
  getAgent: (agentId) => request(`/agents/${encodeURIComponent(agentId)}`),
  submitTask: (agentId, input = {}, metadata = {}) =>
    request("/tasks", {
      method: "POST",
      body: JSON.stringify({ agent_id: agentId, input, metadata }),
    }),
  getTask: (taskId) => request(`/tasks/${encodeURIComponent(taskId)}`),
  listTasks: () => request("/tasks"),

  /* --- Email Agent (agent_01) ------------------------------------------- */
  emailStatus: () => request("/agents/email/status"),
  emailStats: () => request("/agents/email/stats"),
  listEmails: (params = {}) => request(`/agents/email/emails${queryString(params)}`),
  getEmail: (emailId) => request(`/agents/email/emails/${encodeURIComponent(emailId)}`),
  emailSummary: (emailId) =>
    request(`/agents/email/emails/${encodeURIComponent(emailId)}/summary`),
  emailPriority: (emailId) =>
    request(`/agents/email/emails/${encodeURIComponent(emailId)}/priority`),
  rankedEmails: (priority = "") =>
    request(`/agents/email/ranked${queryString({ priority, limit: 100 })}`),
  importEmails: (emails, process = false) =>
    request("/agents/email/emails", {
      method: "POST",
      body: JSON.stringify({ emails, process }),
    }),
  processEmail: (emailId, force = false) =>
    request(`/agents/email/emails/${encodeURIComponent(emailId)}/process`, {
      method: "POST",
      body: JSON.stringify({ force }),
    }),
  processPendingEmails: () =>
    request("/agents/email/process", { method: "POST", body: JSON.stringify({}) }),
  loadEmailSamples: () =>
    request("/agents/email/samples", { method: "POST", body: JSON.stringify({ process: true }) }),

  /* --- Leave Management Agent (agent_02) --------------------------------- */
  leaveStatus: () => request("/agents/leave/status"),
  leaveSubmit: (payload) =>
    request("/agents/leave/requests", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  leaveRequests: (params = {}) => request(`/agents/leave/requests${queryString(params)}`),
  leaveRequest: (id) => request(`/agents/leave/requests/${encodeURIComponent(id)}`),
  leaveBalance: (params = {}) => request(`/agents/leave/balance${queryString(params)}`),
  leaveTeamAvailability: (params = {}) =>
    request(`/agents/leave/team-availability${queryString(params)}`),
  leaveModify: (id, payload) =>
    request(`/agents/leave/requests/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  leaveCancel: (id, payload = {}) =>
    request(`/agents/leave/requests/${encodeURIComponent(id)}/cancel`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  leaveAppeals: (payload) =>
    request(`/agents/leave/appeals${queryString({ request_id: payload.request_id })}`, {
      method: "POST",
      body: JSON.stringify({ reason: payload.reason }),
    }),
  leaveReviews: () => request("/agents/leave/reviews"),
  leaveReviewDecision: (appealId, payload) =>
    request(`/agents/leave/reviews/${encodeURIComponent(appealId)}/decision`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  leaveDecisionHistory: (id) =>
    request(`/agents/leave/requests/${encodeURIComponent(id)}/decision-history`),
  leavePolicies: (params = {}) => request(`/agents/leave/policies${queryString(params)}`),
  leaveCreatePolicy: (payload) =>
    request("/agents/leave/policies", { method: "POST", body: JSON.stringify(payload) }),
  leaveConflictSettings: () => request("/agents/leave/conflict-settings"),
  leaveAutonomy: (payload) =>
    request("/agents/leave/autonomy/toggle", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  leaveOutbox: () => request("/agents/leave/outbox"),
  leaveMetrics: () => request("/agents/leave/metrics"),
  leaveTask: (input, conversationId) =>
    request("/tasks", {
      method: "POST",
      identity: true,
      body: JSON.stringify({
        agent_id: "agent_02",
        input: { ...input, conversation_id: conversationId },
        metadata: {},
      }),
    }),
};

function queryString(params) {
  const pairs = Object.entries(params || {})
    .filter(([, value]) => value !== undefined && value !== null && value !== "")
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(value)}`);
  return pairs.length ? `?${pairs.join("&")}` : "";
}