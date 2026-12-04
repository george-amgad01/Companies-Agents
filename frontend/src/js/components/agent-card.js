/* Agent card component (dashboard). */

import { statusBadge, escapeHtml } from "./status-badge.js";

export function agentCard(agent) {
  return `
    <a class="agent-card" href="#${escapeHtml(agent.route)}">
      <div class="card-header">
        <div>
          <div class="name">${escapeHtml(agent.display_name)}</div>
          <div class="id">${escapeHtml(agent.agent_id)} · ${escapeHtml(agent.directory)}</div>
        </div>
        ${statusBadge(agent.implementation_status)}
      </div>
      <div class="description">${escapeHtml(agent.description)}</div>
      <div class="meta">
        <div>Registration: ${escapeHtml(agent.registration_status)}</div>
        <div>Type: ${escapeHtml(agent.agent_type || "pending owner framework")}</div>
        <div>Route: ${escapeHtml(agent.route)}</div>
      </div>
    </a>`;
}