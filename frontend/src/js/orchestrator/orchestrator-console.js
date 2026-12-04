/* Orchestrator Console — task submission, status, history */

import { api } from "../api/api.js";

const statusBadgeClass = (status) => {
  switch (status) {
    case "completed": return "status-badge status-ready";
    case "pending_configuration": return "status-badge status-pending";
    case "failed": return "status-badge status-unavailable";
    default: return "status-badge status-registered";
  }
};

let selectedAgentId = "agent_01";

export function renderConsole() {
  const select = document.getElementById("console-agent-select");
  const input = document.getElementById("console-task-input");
  const btn = document.getElementById("console-submit-btn");
  const result = document.getElementById("console-result");
  const history = document.getElementById("console-task-history");

  if (!result) return;
  result.innerHTML = '<div class="empty">Submit a task to see the structured result here.</div>';

  if (btn) {
    btn.onclick = async () => {
      btn.disabled = true;
      result.innerHTML = '<div class="loading"></div>';
      try {
        const taskInput = input ? input.value.trim() : "{}";
        const parsed = taskInput === "" ? {} : JSON.parse(taskInput);
        const submitted = await api.submitTask(selectedAgentId, parsed);
        await loadTask(submitted.task_id);
      } catch (err) {
        result.innerHTML = `<div class="error-msg">${escapeHtml(err.message || String(err))}</div>`;
      } finally {
        btn.disabled = false;
      }
    };
  }

  if (select) {
    select.onchange = (e) => { selectedAgentId = e.target.value; };
  }

  loadHistory();
}

async function loadTask(taskId) {
  const result = document.getElementById("console-result");
  try {
    const { task } = await api.getTask(taskId);
    result.innerHTML = `
      <div><strong>Task ID:</strong> ${escapeHtml(task.task_id)}</div>
      <div><strong>Agent:</strong> ${escapeHtml(task.agent_id)}</div>
      <div><strong>Status:</strong> <span class="status-badge ${statusBadgeClass(task.status)}">${escapeHtml(task.status)}</span></div>
      <div><strong>Output:</strong></div>
      <pre>${escapeHtml(JSON.stringify(task.output, null, 2))}</pre>
      ${task.error ? `<div class="error-msg"><strong>Error:</strong> ${escapeHtml(task.error)}</div>` : ""}
    `;
  } catch (err) {
    result.innerHTML = `<div class="error-msg">${escapeHtml(err.message || String(err))}</div>`;
  }
}

async function loadHistory() {
  const history = document.getElementById("console-task-history");
  if (!history) return;
  history.innerHTML = '<h2>Task History</h2><div class="task-list"><div style="color:var(--text-muted);font-size:0.85rem;">Loading&hellip;</div></div>';
  try {
    const { tasks } = await api.listTasks();
    const recent = tasks.slice(0, 10);
    history.innerHTML = `
      <h2>Task History</h2>
      <div class="task-list">
        ${recent.length === 0 ? '<div style="color:var(--text-muted);font-size:0.85rem;">No tasks yet.</div>' : recent.map((t) => `
          <div class="task-item">
            ${escapeHtml(t.task_id)} · ${escapeHtml(t.agent_id)} · <span class="status-badge ${statusBadgeClass(t.status)}">${escapeHtml(t.status)}</span>
          </div>
        `).join("")}
      </div>
    `;
  } catch (err) {
    history.innerHTML = `<h2>Task History</h2><div style="color:var(--danger);">Unable to load history.</div>`;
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
