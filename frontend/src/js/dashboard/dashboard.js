/* Dashboard view — stats and alerts from real backend state */

import { api } from "../api/api.js";

const statusBadgeClass = (status) => {
  switch (status) {
    case "ready": return "status-badge status-ready";
    case "pending_configuration": return "status-badge status-pending";
    case "registered": return "status-badge status-registered";
    default: return "status-badge status-unavailable";
  }
};

export async function renderDashboard() {
  const container = document.getElementById("dashboard-stats");
  const alerts = document.getElementById("dashboard-alerts");
  if (!container) return;

  container.innerHTML = `
    <div class="stat-card">
      <div class="label">Platform</div>
      <div class="value" id="stat-platform">-</div>
    </div>
    <div class="stat-card">
      <div class="label">Registered Agents</div>
      <div class="value" id="stat-agents">-</div>
    </div>
    <div class="stat-card">
      <div class="label">Ready Agents</div>
      <div class="value" id="stat-ready">-</div>
    </div>
    <div class="stat-card">
      <div class="label">Kilo Gateway</div>
      <div class="value" id="stat-ai">-</div>
    </div>
  `;

  try {
    const health = await api.getHealth();
    document.getElementById("stat-platform").textContent = health.status;
    document.getElementById("stat-agents").textContent = health.agents_registered;
    document.getElementById("stat-ready").textContent = health.agents_ready;
    document.getElementById("stat-ai").textContent = health.kilo_gateway;
  } catch (err) {
    document.getElementById("stat-platform").textContent = "unreachable";
    document.getElementById("stat-agents").textContent = "-";
    document.getElementById("stat-ready").textContent = "-";
    document.getElementById("stat-ai").textContent = "-";
  }

  try {
    const agents = (await api.listAgents()).agents || [];
    const pending = agents.filter((a) => a.implementation_status !== "ready");
    const html = `
      <div class="alerts">
        <div class="label">Agent Readiness</div>
        ${agents.length} agent(s) registered, ${agents.filter((a) => a.implementation_status === "ready").length} ready.
        ${pending.length > 0 ? `<div style="margin-top:0.5rem;color:var(--warning);font-size:0.85rem;">${pending.length} agent(s) pending specification: ${pending.map((a) => a.agent_id).join(", ")}</div>` : ""}
      </div>
    `;
    alerts.innerHTML = html;
  } catch (err) {
    alerts.innerHTML = `<div style="color:var(--danger);">Unable to load agent list.</div>`;
  }
}
