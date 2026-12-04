/* Agents view — six agent cards from real registry data */

import { api } from "../api/api.js";

const statusBadgeClass = (status) => {
  switch (status) {
    case "ready": return "status-badge status-ready";
    case "pending_configuration": return "status-badge status-pending";
    case "registered": return "status-badge status-registered";
    default: return "status-badge status-unavailable";
  }
};

export async function renderAgents() {
  const container = document.getElementById("agents-grid");
  const select = document.getElementById("console-agent-select");
  if (!container) return;

  container.innerHTML = '<div style="color:var(--text-muted);font-size:0.85rem;">Loading agents&hellip;</div>';

  try {
    const { agents } = await api.listAgents();
    container.innerHTML = agents.map((a) => `
      <div class="agent-card">
        <div class="card-header">
          <div>
            <div class="name">${escapeHtml(a.name)}</div>
            <div class="id">${escapeHtml(a.agent_id)}</div>
          </div>
          <span class="status-badge ${statusBadgeClass(a.implementation_status)}">${escapeHtml(a.implementation_status.replace(/_/g, " "))}</span>
        </div>
        <div class="description">${escapeHtml(a.description)}</div>
        <div class="meta">
          <div>Status: ${escapeHtml(a.status)}</div>
          <div>Registration: ${escapeHtml(a.registration_status)}</div>
          <div>Interface: ${escapeHtml(a.execution_interface)}</div>
          ${a.permission_requirements && a.permission_requirements.length ? `<div>Permissions: ${a.permission_requirements.join(", ")}</div>` : ""}
        </div>
      </div>
    `).join("");

    if (select) {
      select.innerHTML = agents.map((a) => `<option value="${escapeHtml(a.agent_id)}">${escapeHtml(a.name)} (${escapeHtml(a.agent_id)})</option>`).join("");
    }
  } catch (err) {
    container.innerHTML = `<div style="color:var(--danger);">Unable to load agents: ${err.message}</div>`;
  }
}

function escapeHtml(text) {
  if (text == null) return "";
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
