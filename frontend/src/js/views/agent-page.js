/* Dedicated agent page — overview, workspace, execution info, workflow,
   orchestrator integration, documentation. All task submission goes through
   the central orchestrator. */

import { api } from "../api/api.js";
import { statusBadge, escapeHtml } from "../components/status-badge.js";
import { getProfile } from "../profiles.js";
import { renderEmailAgentDashboard } from "../components/email-agent-dashboard.js";

export async function renderAgentPage(outlet, catalog, directory) {
  const agent =
    catalog.find((a) => a.directory === directory) ||
    (await api.getAgent(directoryToId(directory)).catch(() => null))?.agent;

  if (!agent) {
    outlet.innerHTML = `<h1>Agent not found</h1><div class="error-msg">No agent matches “${escapeHtml(
      directory
    )}”.</div><p><a class="btn" href="#/">Back to dashboard</a></p>`;
    return;
  }

  const profile = getProfile(directory);
  // Some agents (Email, CV & Role, Complaints, Leave Management) have dedicated
  // pages or workspaces; the rest fall back to the generic JSON task workspace.
  const isEmailAgent = agent.agent_id === "agent_01";
  const docs = `agents/${escapeHtml(directory)}/README.md` +
    ` · agents/${escapeHtml(directory)}/AGENT_INFORMATION_AND_RESTRICTIONS.md`;

  outlet.innerHTML = `
    <div class="page-head">
      <div>
        <h1>${escapeHtml(agent.display_name)}</h1>
        <div class="subtitle">${escapeHtml(agent.agent_id)} · <code>${escapeHtml(
    agent.route
  )}</code></div>
      </div>
      ${statusBadge(agent.implementation_status)}
    </div>

    <section class="card">
      <h2 class="section-title">A. Overview</h2>
      <p>${escapeHtml(agent.description)}</p>
      <ul class="kv">
        <li><strong>Purpose:</strong> ${escapeHtml(profile.purpose)}</li>
        <li><strong>Agent type:</strong> ${escapeHtml(agent.agent_type || "pending owner framework")}</li>
        <li><strong>Implementation:</strong> ${escapeHtml(agent.implementation_status)}</li>
        <li><strong>Availability:</strong> ${escapeHtml(agent.status)}</li>
      </ul>
      <div class="grid-2">
        <div>
          <h3>Main responsibilities</h3>
          <ul>${profile.responsibilities.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
        </div>
        <div>
          <h3>Supported use cases</h3>
          <ul>${profile.useCases.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
        </div>
      </div>
    </section>

    <section class="card">
      <h2 class="section-title">B. Agent Workspace</h2>
      ${
        isEmailAgent
          ? '<div id="email-agent-root"><div class="loading"></div></div>'
          : `<p class="muted">Business-specific fields are pending the project owner specification. Submit a JSON task through the central orchestrator.</p>
      <div class="submit-form">
        <label for="agent-input">Task input (JSON)</label>
        <textarea id="agent-input" rows="5">{}</textarea>
        <button id="agent-submit" class="btn">Submit to Orchestrator</button>
        <div id="agent-form-msg"></div>
      </div>`
      }
    </section>

    <section class="card">
      <h2 class="section-title">C. Execution Information</h2>
      <div id="agent-exec" class="result-panel empty">No task submitted yet.</div>
    </section>

    <section class="card">
      <h2 class="section-title">D. Agent Workflow</h2>
      <ol>${profile.workflow.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ol>
      <h3>Out of scope</h3>
      <ul>${profile.outOfScope.map((x) => `<li>${escapeHtml(x)}</li>`).join("")}</ul>
    </section>

    <section class="card">
      <h2 class="section-title">E. Orchestrator Integration</h2>
      <p>Tasks are submitted to <code>POST /api/tasks</code> with <code>agent_id = ${escapeHtml(
    agent.agent_id
  )}</code> and executed by the central LangGraph orchestrator. This page never calls agent internals directly.</p>
    </section>

    <section class="card">
      <h2 class="section-title">F. Documentation</h2>
      <p class="muted">Repository paths (source of truth):</p>
      <p><code>${docs}</code></p>
    </section>
  `;

  const btn = document.getElementById("agent-submit");
  const input = document.getElementById("agent-input");
  const msg = document.getElementById("agent-form-msg");
  const exec = document.getElementById("agent-exec");

  async function loadTask(taskId) {
    try {
      const { task } = await api.getTask(taskId);
      exec.classList.remove("empty");
      exec.innerHTML = `
        <div><strong>Task ID:</strong> ${escapeHtml(task.task_id)}</div>
        <div><strong>Status:</strong> ${statusBadge(task.status)}</div>
        <div><strong>Output:</strong></div>
        <pre>${escapeHtml(JSON.stringify(task.output, null, 2))}</pre>
        ${task.error ? `<div class="error-msg"><strong>Error:</strong> ${escapeHtml(task.error)}</div>` : ""}`;
    } catch (err) {
      exec.classList.remove("empty");
      exec.innerHTML = `<div class="error-msg">${escapeHtml(err.message || String(err))}</div>`;
    }
  }

  if (isEmailAgent) {
    const emailRoot = document.getElementById("email-agent-root");
    if (emailRoot) await renderEmailAgentDashboard(emailRoot);
    return;
  }

  btn.onclick = async () => {
    btn.disabled = true;
    msg.innerHTML = '<span class="loading"></span> Submitting…';
    try {
      const raw = input.value.trim() || "{}";
      const parsed = JSON.parse(raw);
      const submitted = await api.submitTask(agent.agent_id, parsed);
      msg.innerHTML = `<div class="success-msg">Submitted ${escapeHtml(
        submitted.task_id
      )} (${escapeHtml(submitted.status)}).</div>`;
      await loadTask(submitted.task_id);
    } catch (err) {
      msg.innerHTML = `<div class="error-msg">${escapeHtml(
        err.message || String(err)
      )}</div>`;
    } finally {
      btn.disabled = false;
    }
  };
}

function directoryToId(directory) {
  // Fallback lookup only; catalog normally resolves this.
  const map = {
    email: "agent_01",
    vacation_requests: "agent_02",
    customer_complaints: "agent_03",
    cv_role: "agent_04",
    new_employee: "agent_05",
    meeting: "agent_06",
  };
  return map[directory] || directory;
}