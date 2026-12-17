/* Dashboard view — real backend health, agents, recent tasks. */

import { api } from "../api/api.js";
import { agentCard } from "../components/agent-card.js";
import { taskList } from "../components/task-list.js";
import { escapeHtml } from "../components/status-badge.js";
import { renderEmployeeTaskStats } from "../components/employee-task-stats.js";

export async function renderDashboard(outlet, catalog) {
  outlet.innerHTML = `
    <h1>Dashboard</h1>
    <div class="stats-grid" id="dash-stats">
      <div class="stat-card"><div class="label">Platform</div><div class="value" id="s-platform">–</div></div>
      <div class="stat-card"><div class="label">Registered</div><div class="value" id="s-agents">–</div></div>
      <div class="stat-card"><div class="label">Ready</div><div class="value" id="s-ready">–</div></div>
      <div class="stat-card"><div class="label">Kilo Gateway</div><div class="value" id="s-ai">–</div></div>
    </div>
    <div class="alerts" id="dash-alerts"></div>
    <h2 class="section-title">Agents</h2>
    <div class="agent-grid" id="dash-agents"></div>
    <h2 class="section-title">Recent Tasks</h2>
    <div class="task-history" id="dash-tasks"><div class="empty-state">Loading&hellip;</div></div>
  `;

  // Agents (from catalog already loaded; refresh to be safe)
  const agents = catalog && catalog.length ? catalog : (await api.listAgents()).agents;
  document.getElementById("dash-agents").innerHTML = agents.map(agentCard).join("");

  // Health
  try {
    const h = await api.getHealth();
    document.getElementById("s-platform").textContent = h.status;
    document.getElementById("s-agents").textContent = h.agents_registered;
    document.getElementById("s-ready").textContent = h.agents_ready;
    document.getElementById("s-ai").textContent = h.kilo_gateway;
    const pending = agents.filter((a) => a.implementation_status !== "ready");
    document.getElementById("dash-alerts").innerHTML = `
      <div class="label">Readiness</div>
      <div>${agents.length} registered · ${agents.length - pending.length} ready.</div>
      ${
        pending.length
          ? `<div class="warn">Pending specification: ${pending
              .map((a) => escapeHtml(a.display_name))
              .join(", ")}</div>`
          : ""
      }`;
  } catch (err) {
    document.getElementById("s-platform").textContent = "unreachable";
    document.getElementById("dash-alerts").innerHTML =
      '<div class="error-msg">Backend unreachable. Is Flask running on :5000?</div>';
  }

  // Recent tasks
  try {
    const { tasks } = await api.listTasks();
    document.getElementById("dash-tasks").innerHTML = taskList(tasks, 8);
  } catch (err) {
    document.getElementById("dash-tasks").innerHTML =
      '<div class="error-msg">Unable to load tasks.</div>';
  }

  // Employee task monitoring (Meeting Agent).
  const employeeStats = document.createElement("div");
  outlet.appendChild(employeeStats);
  await renderEmployeeTaskStats(employeeStats);
}