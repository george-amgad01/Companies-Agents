/* Frontend API client — Fetch-based communication with the Flask backend.
   All calls go through the central orchestrator REST API. No agent internals
   are called directly. */

const API_BASE = (() => {
  const configured = document.documentElement.dataset.apiBaseUrl;
  if (configured) return configured.replace(/\/$/, "");
  return "/api";
})();

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const headers = { "Content-Type": "application/json", ...options.headers };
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
};