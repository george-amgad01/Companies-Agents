/* Task list component. */

import { statusBadge, escapeHtml } from "./status-badge.js";

export function taskList(tasks, limit = 10) {
  const recent = (tasks || []).slice(0, limit);
  if (recent.length === 0) {
    return '<div class="empty-state">No tasks yet.</div>';
  }
  return `<div class="task-list">${recent
    .map(
      (t) => `
    <div class="task-item">
      <span class="task-id">${escapeHtml(t.task_id)}</span>
      <span class="task-agent">${escapeHtml(t.agent_id)}</span>
      ${statusBadge(t.status)}
    </div>`
    )
    .join("")}</div>`;
}