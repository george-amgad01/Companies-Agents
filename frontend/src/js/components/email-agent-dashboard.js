/* Email Agent dashboard (agent_01).
   Real data only: stats, ranked list, priority filters and a detail panel that
   reads the stored analysis from the Flask API. No mock results. */

import { api } from "../api/api.js";
import { escapeHtml } from "../components/status-badge.js";

const PRIORITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
const FILTERS = [{ value: "", label: "All" }].concat(
  PRIORITIES.map((p) => ({ value: p, label: p.charAt(0) + p.slice(1).toLowerCase() }))
);

const state = {
  priority: "",
  search: "",
  emails: [],
  stats: null,
  status: null,
  selectedId: null,
  loading: false,
};

export async function renderEmailAgentDashboard(root) {
  root.innerHTML = template();
  wire(root);
  await refresh(root, { loadDetail: true });
}

function template() {
  return `
    <div class="email-agent" id="ea-app">
      <div class="email-head">
        <div>
          <h3 class="email-title">Inbox intelligence</h3>
          <p class="muted">Every email below was summarised, classified and ranked by the backend. The sample set covers a critical deadline, an urgent manager request, a meeting invitation, a company announcement, a newsletter, an invoice deadline and misleading urgency wording.</p>
        </div>
        <div class="email-actions">
          <button class="btn btn-ghost" id="ea-refresh" type="button">Refresh</button>
          <button class="btn btn-ghost" id="ea-samples" type="button">Load sample emails</button>
          <button class="btn" id="ea-process" type="button">Process pending</button>
        </div>
      </div>

      <div class="email-meta" id="ea-meta"></div>
      <div class="stats-grid email-stats" id="ea-stats"></div>

      <div class="email-toolbar">
        <div class="filter-group" id="ea-filters"></div>
        <input id="ea-search" class="email-search" type="search" placeholder="Search subject, sender or body" />
      </div>

      <div class="email-body">
        <div class="email-list" id="ea-list"></div>
        <aside class="email-detail" id="ea-detail"></aside>
      </div>

      <details class="email-import">
        <summary>Import an email as JSON</summary>
        <p class="muted">Paste one email object or an array. Required: <code>sender</code> plus a <code>subject</code> or <code>body</code>.</p>
        <textarea id="ea-import-json" rows="8">{
  "sender": "sara.adel@company.com",
  "sender_name": "Sara Adel (HR Manager)",
  "subject": "Contract signature needed",
  "body": "Please sign the contract by tomorrow 4 PM so payroll is not delayed."
}</textarea>
        <div class="email-import-actions">
          <button class="btn" id="ea-import" type="button">Import &amp; process</button>
          <span id="ea-import-msg" class="muted"></span>
        </div>
      </details>

      <div id="ea-message" class="email-message"></div>
    </div>`;
}

function wire(root) {
  root.querySelector("#ea-refresh").addEventListener("click", () => refresh(root));

  root.querySelector("#ea-samples").addEventListener("click", () =>
    runAction(root, "Loading sample emails...", async () => {
      const result = await api.loadEmailSamples();
      return `Imported ${result.imported_count} email(s), processed ${result.processed_count}.`;
    })
  );

  root.querySelector("#ea-process").addEventListener("click", () =>
    runAction(root, "Processing pending emails...", async () => {
      const result = await api.processPendingEmails();
      return `Processed ${result.processed_count} email(s).`;
    })
  );

  root.querySelector("#ea-import").addEventListener("click", () =>
    runAction(
      root,
      "Importing...",
      async () => {
        const raw = root.querySelector("#ea-import-json").value.trim();
        const parsed = JSON.parse(raw);
        const emails = Array.isArray(parsed) ? parsed : [parsed];
        const imported = await api.importEmails(emails, true);
        return `Imported ${imported.imported_count}, skipped ${imported.duplicate_count} duplicate(s).`;
      },
      "#ea-import-msg"
    )
  );

  root.querySelector("#ea-search").addEventListener("input", (event) => {
    state.search = event.target.value.trim();
    refresh(root, { keepSelection: true });
  });

  root.querySelector("#ea-filters").addEventListener("click", (event) => {
    const button = event.target.closest("[data-priority]");
    if (!button) return;
    state.priority = button.dataset.priority || "";
    refresh(root, { keepSelection: true });
  });

  root.querySelector("#ea-list").addEventListener("click", (event) => {
    const row = event.target.closest("[data-email-id]");
    if (!row) return;
    select(root, row.dataset.emailId);
  });
}

async function runAction(root, pendingText, action, messageSelector = "#ea-message") {
  setMessage(root, pendingText, "pending", messageSelector);
  try {
    const text = await action();
    setMessage(root, text, "ok", messageSelector);
    await refresh(root, { loadDetail: true });
  } catch (err) {
    setMessage(root, err.message || String(err), "error", messageSelector);
  }
}

function setMessage(root, text, kind, selector = "#ea-message") {
  const el = root.querySelector(selector);
  if (!el) return;
  el.className = selector === "#ea-message" ? `email-message ${kind}` : "muted";
  el.textContent = text;
}

async function refresh(root, options = {}) {
  if (state.loading) return;
  state.loading = true;
  root.querySelector("#ea-list").innerHTML = '<div class="loading"></div>';
  try {
    const [stats, status, ranked] = await Promise.all([
      api.emailStats(),
      api.emailStatus().catch(() => null),
      state.search
        ? api.listEmails({ q: state.search, limit: 100 })
        : api.rankedEmails(state.priority),
    ]);
    state.stats = stats.stats;
    state.status = status ? status.agent : null;

    let emails = ranked.emails || [];
    if (state.search) {
      emails = emails
        .filter((email) => !state.priority || email.priority === state.priority)
        .sort((a, b) => (a.rank || 999) - (b.rank || 999));
    }
    state.emails = emails;
    if (!options.keepSelection) state.selectedId = null;
    if (!state.selectedId && emails.length) state.selectedId = emails[0].email_id;

    renderStats(root);
    renderMeta(root);
    renderFilters(root);
    renderList(root);
    await renderDetail(root);
  } catch (err) {
    root.querySelector("#ea-list").innerHTML =
      `<div class="error-msg">${escapeHtml(err.message || String(err))}</div>`;
  } finally {
    state.loading = false;
  }
}

function renderStats(root) {
  const stats = state.stats || {};
  const cards = [
    { label: "Emails processed", value: stats.processed || 0, kind: "total" },
    { label: "Critical", value: stats.critical || 0, kind: "critical" },
    { label: "High", value: stats.high || 0, kind: "high" },
    { label: "Medium", value: stats.medium || 0, kind: "medium" },
    { label: "Low", value: stats.low || 0, kind: "low" },
  ];
  root.querySelector("#ea-stats").innerHTML = cards
    .map(
      (card) => `
      <div class="stat-card email-stat email-stat-${card.kind}">
        <div class="email-stat-value">${card.value}</div>
        <div class="email-stat-label">${card.label}</div>
      </div>`
    )
    .join("");
}

function renderMeta(root) {
  const status = state.status;
  if (!status) {
    root.querySelector("#ea-meta").innerHTML = "";
    return;
  }
  const database = status.database || {};
  const llm = status.llm || {};
  const engine = llm.configured
    ? `Kilo Gateway (${escapeHtml(llm.model || "model set")})`
    : "Deterministic engine (Kilo Gateway not configured)";
  root.querySelector("#ea-meta").innerHTML = `
    <span class="chip chip-ok">DB: ${escapeHtml(database.dialect || "unknown")}${
    database.fallback_in_use ? " (local fallback)" : ""
  }</span>
    <span class="chip ${llm.configured ? "chip-ok" : "chip-warn"}">Engine: ${engine}</span>
    <span class="chip">Pending: ${(state.stats && state.stats.pending) || 0}</span>`;
}

function renderFilters(root) {
  root.querySelector("#ea-filters").innerHTML = FILTERS.map(
    (filter) => `
      <button type="button" class="filter-btn ${state.priority === filter.value ? "active" : ""}"
        data-priority="${filter.value}">${filter.label}</button>`
  ).join("");
}

function renderList(root) {
  const list = root.querySelector("#ea-list");
  if (!state.emails.length) {
    list.innerHTML = `<div class="empty-state">No emails yet. Use <strong>Load sample emails</strong> to import the test set, or import your own above.</div>`;
    return;
  }
  list.innerHTML = state.emails
    .map((email) => {
      const deadline = (email.deadlines || [])[0];
      return `
      <button type="button" class="email-row ${email.email_id === state.selectedId ? "selected" : ""}"
        data-email-id="${escapeHtml(email.email_id)}">
        <span class="email-rank">#${email.rank == null ? "-" : email.rank}</span>
        <span class="email-row-main">
          <span class="email-subject">${escapeHtml(email.subject || "(no subject)")}</span>
          <span class="email-sender">${escapeHtml(email.sender_name || email.sender)} &middot; ${escapeHtml(
        formatDate(email.received_at)
      )}</span>
          <span class="email-snippet">${escapeHtml(email.summary || "Not processed yet.")}</span>
          <span class="email-chips">
            ${priorityBadge(email.priority)}
            ${deadline ? `<span class="chip chip-deadline">Deadline: ${escapeHtml(deadline.text)}</span>` : ""}
            ${email.reply_required ? '<span class="chip chip-warn">Reply needed</span>' : ""}
            ${
              email.processing_status !== "processed"
                ? `<span class="chip">${escapeHtml(email.processing_status)}</span>`
                : ""
            }
          </span>
        </span>
      </button>`;
    })
    .join("");
}

async function select(root, emailId) {
  state.selectedId = emailId;
  renderList(root);
  await renderDetail(root);
}

async function renderDetail(root) {
  const detail = root.querySelector("#ea-detail");
  const summary = state.emails.find((email) => email.email_id === state.selectedId);
  if (!summary) {
    detail.innerHTML = `<div class="empty-state">Select an email to see its full analysis.</div>`;
    return;
  }
  let email = summary;
  if (summary.processing_status === "processed") {
    try {
      const full = await api.getEmail(summary.email_id);
      email = full.email;
    } catch (err) {
      detail.innerHTML = `<div class="error-msg">${escapeHtml(err.message || String(err))}</div>`;
      return;
    }
  }

  const deadlines = email.deadlines || [];
  const keyPoints = email.key_points || [];
  detail.innerHTML = `
    <div class="detail-head">
      ${priorityBadge(email.priority)}
      <span class="muted">score ${formatNumber(email.priority_score)}/100 &middot; confidence ${formatNumber(
    email.confidence
  )}</span>
    </div>
    <h3 class="detail-subject">${escapeHtml(email.subject || "(no subject)")}</h3>
    <p class="detail-sender">${escapeHtml(email.sender_name || email.sender)}${
    email.recipient ? ` &rarr; ${escapeHtml(email.recipient)}` : ""
  } &middot; ${escapeHtml(formatDate(email.received_at))}</p>

    <h4>Summary</h4>
    <p>${escapeHtml(email.summary || "This email has not been processed yet.")}</p>

    ${
      keyPoints.length
        ? `<h4>Main points</h4><ul>${keyPoints.map((point) => `<li>${escapeHtml(point)}</li>`).join("")}</ul>`
        : ""
    }

    <h4>Why this priority</h4>
    <p class="detail-explanation">${escapeHtml(email.priority_explanation || "No explanation stored.")}</p>

    <h4>Deadlines</h4>
    ${
      deadlines.length
        ? `<ul class="deadline-list">${deadlines
            .map(
              (deadline) =>
                `<li><strong>${escapeHtml(deadline.text)}</strong>${
                  deadline.resolved_at ? ` &middot; ${escapeHtml(formatDate(deadline.resolved_at))}` : ""
                }</li>`
            )
            .join("")}</ul>`
        : '<p class="muted">No date or deadline found in this email.</p>'
    }

    <h4>Required action</h4>
    <p>${escapeHtml(email.required_action || "No explicit action requested.")}</p>
    <p class="muted">Reply needed: <strong>${email.reply_required ? "yes" : "no"}</strong> &middot; Topic: ${escapeHtml(
    email.main_topic || "-"
  )}</p>
    <p class="detail-foot">Engine: ${escapeHtml(email.engine || "-")}${
    email.llm_status ? ` (${escapeHtml(email.llm_status)})` : ""
  } &middot; Language: ${escapeHtml(email.language || "-")} &middot; Status: ${escapeHtml(
    email.processing_status
  )}</p>
    ${
      email.body
        ? `<details class="detail-body"><summary>Original email</summary><pre>${escapeHtml(
            email.body
          )}</pre></details>`
        : ""
    }`;
}

function priorityBadge(priority) {
  if (!priority) return '<span class="priority-badge priority-none">unprocessed</span>';
  return `<span class="priority-badge priority-${priority.toLowerCase()}">${escapeHtml(priority)}</span>`;
}

function formatNumber(value) {
  if (value === null || value === undefined) return "-";
  return String(Math.round(Number(value) * 10) / 10);
}

function formatDate(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
