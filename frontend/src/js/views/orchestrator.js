/* Central Orchestrator page — registry, task submission, lifecycle, history. */

import { api } from "../api/api.js";
import { statusBadge, escapeHtml } from "../components/status-badge.js";
import { taskList } from "../components/task-list.js";

export async function renderOrchestrator(outlet, catalog) {
  const agents = catalog && catalog.length ? catalog : (await api.listAgents()).agents;

  outlet.innerHTML = `
    <h1>Central Orchestrator</h1>
    <div class="alerts" id="orch-status"></div>

    <section class="card">
      <h2 class="section-title">Agent Registry</h2>
      <table class="table">
        <thead><tr><th>ID</th><th>Name</th><th>Directory</th><th>Type</th><th>Implementation</th><th>Route</th></tr></thead>
        <tbody>
          ${agents
            .map(
              (a) => `<tr>
              <td><code>${escapeHtml(a.agent_id)}</code></td>
              <td>${escapeHtml(a.display_name)}</td>
              <td><code>${escapeHtml(a.directory)}</code></td>
              <td>${escapeHtml(a.agent_type || "TBD")}</td>
              <td>${statusBadge(a.implementation_status)}</td>
              <td><a href="#${escapeHtml(a.route)}">${escapeHtml(a.route)}</a></td>
            </tr>`
            )
            .join("")}
        </tbody>
      </table>
    </section>

    <section class="card">
      <h2 class="section-title">Submit a Task</h2>
      <div class="submit-form">
        <label for="orch-agent">Agent</label>
        <select id="orch-agent">
          ${agents
            .map(
              (a) =>
                `<option value="${escapeHtml(a.agent_id)}">${escapeHtml(
                  a.display_name
                )} (${escapeHtml(a.agent_id)})</option>`
            )
            .join("")}
        </select>
        <label for="orch-input">Task input (JSON)</label>
        <textarea id="orch-input" rows="4">{}</textarea>
        <button id="orch-submit" class="btn">Submit Task</button>
        <div id="orch-msg"></div>
      </div>
    </section>

    <section class="card">
      <h2 class="section-title">Execution Result</h2>
      <div id="orch-result" class="result-panel empty">Submit a task to see the structured result.</div>
    </section>

    <section class="card">
      <h2 class="section-title">Task History</h2>
      <div id="orch-history"><div class="empty-state">Loading&hellip;</div></div>
    </section>
  `;

  try {
    const s = await api.getOrchestratorStatus();
    const o = s.orchestrator || s;
    document.getElementById("orch-status").innerHTML =
      `<div class="label">Orchestrator</div>` +
      `<div>initialized: ${escapeHtml(o.initialized)} · graph_compiled: ${escapeHtml(
        o.graph_compiled
      )} · agents_registered: ${escapeHtml(o.agents_registered)} · agents_ready: ${escapeHtml(
        o.agents_ready
      )}`;
  } catch (err) {
    document.getElementById("orch-status").innerHTML =
      '<div class="error-msg">Unable to load orchestrator status.</div>';
  }

  const btn = document.getElementById("orch-submit");
  const sel = document.getElementById("orch-agent");
  const input = document.getElementById("orch-input");
  const msg = document.getElementById("orch-msg");
  const result = document.getElementById("orch-result");

  async function loadTask(taskId) {
    try {
      const { task } = await api.getTask(taskId);
      result.classList.remove("empty");
      result.innerHTML = `
        <div><strong>Task ID:</strong> ${escapeHtml(task.task_id)}</div>
        <div><strong>Agent:</strong> ${escapeHtml(task.agent_id)}</div>
        <div><strong>Status:</strong> ${statusBadge(task.status)}</div>
        <div><strong>History:</strong></div>
        <pre>${escapeHtml(JSON.stringify(task.history || [], null, 2))}</pre>
        <div><strong>Output:</strong></div>
        <pre>${escapeHtml(JSON.stringify(task.output, null, 2))}</pre>
        ${task.error ? `<div class="error-msg"><strong>Error:</strong> ${escapeHtml(task.error)}</div>` : ""}`;
      await loadHistory();
    } catch (err) {
      result.classList.remove("empty");
      result.innerHTML = `<div class="error-msg">${escapeHtml(err.message || String(err))}</div>`;
    }
  }

  async function loadHistory() {
    const hist = document.getElementById("orch-history");
    try {
      const { tasks } = await api.listTasks();
      hist.innerHTML = taskList(tasks, 10);
    } catch (err) {
      hist.innerHTML = '<div class="error-msg">Unable to load history.</div>';
    }
  }

  btn.onclick = async () => {
    btn.disabled = true;
    msg.innerHTML = '<span class="loading"></span> Submitting…';
    try {
      const raw = input.value.trim() || "{}";
      const parsed = JSON.parse(raw);
      const submitted = await api.submitTask(sel.value, parsed);
      msg.innerHTML = `<div class="success-msg">Submitted ${escapeHtml(
        submitted.task_id
      )} · ${escapeHtml(submitted.status)}.</div>`;
      await loadTask(submitted.task_id);
    } catch (err) {
      msg.innerHTML = `<div class="error-msg">${escapeHtml(err.message || String(err))}</div>`;
    } finally {
      btn.disabled = false;
    }
  };

  await loadHistory();
}