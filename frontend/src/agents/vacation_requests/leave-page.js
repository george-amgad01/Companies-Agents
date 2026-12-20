/* Agent 02 — premium Leave Management workspace (Vanilla JS, no framework). */
import { leaveApi } from "./api.js";
import { escapeHtml } from "../../js/components/status-badge.js";
import "./styles.css";

const SECTIONS = [
  ["assistant", "Leave assistant", '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>'],
  ["history", "Balance & history", '<path d="M3 3v18h18M7 15l4-4 3 3 5-6"/>'],
  ["team", "Team availability", '<path d="M3 5h18v16H3zM3 9h18M8 3v4M16 3v4"/>'],
  ["reviews", "HR review", '<path d="M9 11l3 3L22 4M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>'],
  ["appeals", "Appeals", '<path d="M12 8v4M12 16h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>'],
  ["config", "Policy & autonomy", '<path d="M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.8 2.8-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.6V21h-4v-.1A1.7 1.7 0 0 0 8.9 19a1.7 1.7 0 0 0-1.9.3l-.1.1L4.1 16.6l.1-.1a1.7 1.7 0 0 0 .3-1.9A1.7 1.7 0 0 0 2.9 13H3V9h-.1A1.7 1.7 0 0 0 4.5 7.4l-.1-.1L7.2 4.5l.1.1A1.7 1.7 0 0 0 9.2 5a1.7 1.7 0 0 0 1-1.6V3h4v.4A1.7 1.7 0 0 0 15.2 5a1.7 1.7 0 0 0 1.9-.3l.1-.1 2.8 2.8-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.6 1H21v4h.1a1.7 1.7 0 0 0-1.7 1z"/>'],
];

const ICON = (path) =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;

function identity() {
  try {
    return JSON.parse(localStorage.getItem("company_agent_identity") || "null") || {};
  } catch (_) {
    return {};
  }
}

function statusTone(status) {
  const s = String(status || "").toUpperCase();
  if (["APPROVED", "COMPLETED", "CANCEL_COMPLETED"].includes(s)) return "approved";
  if (["REJECTED", "FAILED", "CANCEL_REJECTED"].includes(s)) return "clay";
  if (["HUMAN_REVIEW", "NEEDS_INFORMATION", "ALTERNATIVE_PROPOSED", "PENDING"].includes(s)) return "warn";
  return "muted";
}

function badge(status) {
  return `<span class="lm-badge" data-tone="${statusTone(status)}">${escapeHtml(String(status || "pending").replace(/_/g, " "))}</span>`;
}

function field(id, label, type, value, placeholder) {
  return `<div class="lm-field"><label for="${id}">${escapeHtml(label)}</label>
    <input id="${id}" class="lm-input" type="${type}" value="${escapeHtml(value || "")}" placeholder="${escapeHtml(placeholder || "")}"></div>`;
}

function feedback(id) {
  return `<div id="${id}" class="lm-feedback" role="status" aria-live="polite"></div>`;
}

function show(id, text, kind) {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = text || "";
  el.dataset.kind = kind || "";
}

async function withLoading(buttonId, fn, errorId) {
  const button = document.getElementById(buttonId);
  if (button) {
    button.disabled = true;
    button.dataset.busy = "true";
  }
  try {
    return await fn();
  } catch (err) {
    show(errorId, err.message || String(err), "error");
    return null;
  } finally {
    if (button) {
      button.disabled = false;
      delete button.dataset.busy;
    }
  }
}

export async function renderLeavePage(outlet, catalog, directory) {
  const agent = (catalog || []).find((a) => a.directory === directory);
  const id = identity();
  let systemStatus = null;
  try {
    systemStatus = (await leaveApi.status()).status;
  } catch (_) {
    systemStatus = null;
  }
  const mode = systemStatus?.autonomy_mode || "unknown";
  const policyReady = systemStatus?.autonomous_writes_allowed ? "Approved policy required" : "Execution blocked";
  const isDevelopment = String(systemStatus?.auth_mode || "").toLowerCase() === "development";
  let demoIdentities = [];
  if (isDevelopment) {
    try {
      demoIdentities = (await leaveApi.demoIdentities()).identities || [];
    } catch (_) {
      demoIdentities = [];
    }
  }
  const activeRoles = id.roles || ["employee"];

  outlet.innerHTML = `
  <div class="lm-page" lang="en" dir="ltr">
    <header class="lm-hero">
      <div>
        <div class="lm-kicker">${escapeHtml(agent ? agent.agent_id : "agent_02")} · People operations</div>
        <h1>Leave Management</h1>
        <p class="lm-lede">A policy-bounded assistant for leave requests, balances, coverage and human review. Every decision is validated before it becomes an action.</p>
      </div>
      <div style="display:flex;flex-direction:column;gap:.5rem;align-items:flex-end">
        <span class="lm-mode" data-mode="${escapeHtml(mode)}"><span class="lm-dot"></span> Mode: ${escapeHtml(mode)}</span>
        <span class="lm-help">${escapeHtml(policyReady)}</span>
        <span class="lm-help">Active identity: ${escapeHtml(id.actor || "none")} · ${escapeHtml(activeRoles.join(", "))}</span>
      </div>
    </header>

    <nav class="lm-tabs" role="tablist" aria-label="Leave management sections">
      ${SECTIONS.map(([key, label, path], i) => `
        <button class="lm-tab" role="tab" data-tab="${key}" id="lm-tab-${key}"
          aria-controls="lm-panel-${key}" aria-selected="${i === 0}">${ICON(path)}${escapeHtml(label)}</button>`).join("")}
    </nav>

    <section class="lm-panel" id="lm-panel-assistant" role="tabpanel" aria-labelledby="lm-tab-assistant">
      <div class="lm-cols">
        <div class="lm-chat">
          <div class="lm-chat-log" id="lm-log" aria-live="polite">
            <div class="lm-empty"><strong>How can I help with leave?</strong>
              Describe your request in plain language — dates, leave type and a short reason.
              I will ask for anything missing and show how a decision was reached.</div>
          </div>
          <form class="lm-composer" id="lm-form">
            <div class="lm-input-wrap">
              <label for="lm-message">Your request</label>
              <textarea id="lm-message" class="lm-input" rows="2" dir="auto"
                placeholder="e.g. I need annual leave from 2026-12-28 to 2026-12-31"></textarea>
              <div id="lm-compose-msg" class="lm-feedback" role="status" aria-live="polite"></div>
            </div>
            <button class="lm-btn" type="submit" id="lm-send">Send request</button>
          </form>
        </div>
        <div class="lm-grid">
          <div class="lm-card">
            <h2 class="lm-section-title">Structured request</h2>
            <div class="lm-field"><label for="lr-type">Leave type</label><input id="lr-type" class="lm-input" value="annual"></div>
            <div class="lm-row" style="margin-top:1rem">
              ${field("lr-start", "Start date", "date", "", "")}
              ${field("lr-end", "End date", "date", "", "")}
            </div>
            <div class="lm-field" style="margin-top:1rem"><label for="lr-reason">Reason (optional)</label>
              <input id="lr-reason" class="lm-input" dir="auto" placeholder="Short reason"></div>
            <div class="lm-inline-actions">
              <button class="lm-btn" id="lr-submit" data-variant="ghost">Submit structured</button>
            </div>
            ${feedback("lr-msg")}
          </div>
          <div class="lm-card">
            <h2 class="lm-section-title">Your identity (development)</h2>
            <p class="lm-help">${isDevelopment ? "Select a demo identity below, or edit the explicit fields. Production uses a signed bearer token." : "Production uses a signed bearer token; dev identity switching is unavailable."}</p>
            ${isDevelopment && demoIdentities.length ? `
            <div class="lm-row" style="margin-top:1rem">
              <div class="lm-field"><label for="li-demo">Demo identity</label>
                <select id="li-demo" class="lm-input">
                  ${demoIdentities.map((item) => `<option value="${escapeHtml(item.id)}">${escapeHtml(item.id)} — ${escapeHtml(item.description)}</option>`).join("")}
                </select>
              </div>
              <div class="lm-field" style="align-self:end"><button class="lm-btn" id="li-use-demo">Use identity</button></div>
            </div>` : ""}
            <div class="lm-row" style="margin-top:1rem">
              ${field("li-actor", "Actor", "text", id.actor || "", "emp-1")}
              ${field("li-employee", "Employee ID", "text", id.employee || "", "emp-1")}
              ${field("li-roles", "Roles", "text", (id.roles || ["employee"]).join(","), "employee")}
              ${field("li-team", "Team", "text", id.team || "", "team-a")}
              ${field("li-independent", "Independent approver", "text", id.independentApprover || "", "demo_reviewer_2")}
            </div>
            <div class="lm-inline-actions"><button class="lm-btn" id="li-save" data-variant="ghost">Save identity</button></div>
            ${feedback("li-msg")}
          </div>
        </div>
      </div>
    </section>

    <section class="lm-panel" id="lm-panel-history" role="tabpanel" aria-labelledby="lm-tab-history" hidden>
      <div class="lm-card">
        <h2 class="lm-section-title">Leave balance</h2>
        <div class="lm-row">
          ${field("lb-employee", "Employee (HR only)", "text", "", "leave blank for self")}
          ${field("lb-type", "Leave type", "text", "annual", "annual")}
        </div>
        <div class="lm-inline-actions"><button class="lm-btn" id="lb-load">Load balance</button></div>
        <div id="lb-result" class="lm-help" style="margin-top:1rem">No balance loaded.</div>
      </div>
      <div class="lm-card" style="margin-top:1.25rem">
        <h2 class="lm-section-title">Request history</h2>
        <div class="lm-inline-actions"><button class="lm-btn" id="lh-load" data-variant="ghost">Refresh</button></div>
        <div id="lh-list" style="margin-top:1rem" class="lm-help">No requests loaded.</div>
        <div id="lh-detail" style="margin-top:1rem"></div>
      </div>
    </section>

    <section class="lm-panel" id="lm-panel-team" role="tabpanel" aria-labelledby="lm-tab-team" hidden>
      <div class="lm-card">
        <h2 class="lm-section-title">Team availability</h2>
        <div class="lm-row">
          ${field("lt-team", "Team", "text", id.team || "", "team-a")}
          ${field("lt-start", "From", "date", "", "")}
          ${field("lt-end", "To", "date", "", "")}
        </div>
        <div class="lm-inline-actions"><button class="lm-btn" id="lt-load">Check coverage</button></div>
        <div id="lt-result" style="margin-top:1.25rem" class="lm-help">Select a date range.</div>
      </div>
    </section>

    <section class="lm-panel" id="lm-panel-reviews" role="tabpanel" aria-labelledby="lm-tab-reviews" hidden>
      <div class="lm-card">
        <h2 class="lm-section-title">Human-review queue</h2>
        <div class="lm-inline-actions"><button class="lm-btn" id="hr-load" data-variant="ghost">Load queue</button></div>
        <div id="hr-list" style="margin-top:1rem" class="lm-help">No queue loaded.</div>
        <div class="lm-row" style="margin-top:1.5rem">
          ${field("hr-appeal", "Appeal ID", "text", "", "app_...")}
          <div class="lm-field"><label for="hr-decision">Decision</label>
            <select id="hr-decision" class="lm-input"><option value="approve">Approve</option><option value="reject">Reject</option></select></div>
          ${field("hr-reason", "Reason", "text", "", "Decision reason")}
        </div>
        <div class="lm-inline-actions"><button class="lm-btn" id="hr-decide">Record decision</button></div>
        ${feedback("hr-msg")}
      </div>
    </section>

    <section class="lm-panel" id="lm-panel-appeals" role="tabpanel" aria-labelledby="lm-tab-appeals" hidden>
      <div class="lm-card">
        <h2 class="lm-section-title">Submit an appeal</h2>
        <p class="lm-help">An appeal is reviewed by an authorized human. It never bypasses policy or coverage checks.</p>
        <div class="lm-row" style="margin-top:1rem">
          ${field("ap-request", "Request ID", "text", "", "req_...")}
          ${field("ap-reason", "Appeal reason", "text", "", "Why should this be reviewed?")}
        </div>
        <div class="lm-inline-actions"><button class="lm-btn" id="ap-submit">Submit appeal</button>
          <button class="lm-btn" id="ap-refresh" data-variant="ghost">Refresh status</button></div>
        ${feedback("ap-msg")}
        <div id="ap-status" style="margin-top:1rem" class="lm-help"></div>
      </div>
    </section>

    <section class="lm-panel" id="lm-panel-config" role="tabpanel" aria-labelledby="lm-tab-config" hidden>
      <div class="lm-card">
        <h2 class="lm-section-title">Autonomy & readiness</h2>
        <div id="cfg-status" class="lm-help">Loading…</div>
        <div class="lm-note" style="margin-top:1rem">Execution is disabled until an HR owner approves real policy values. Simulation and shadow modes never change authoritative leave state.</div>
        <div class="lm-row" style="margin-top:1.25rem">
          <div class="lm-field"><label for="cfg-mode">Mode</label>
            <select id="cfg-mode" class="lm-input"><option>simulation</option><option>shadow</option><option>limited</option><option>controlled</option><option>off</option></select></div>
          <div class="lm-field"><label for="cfg-kill">Kill switch</label>
            <select id="cfg-kill" class="lm-input"><option value="off">off</option><option value="on">on</option></select></div>
        </div>
        <div class="lm-inline-actions"><button class="lm-btn" id="cfg-toggle" data-variant="clay">Update autonomy</button></div>
        ${feedback("cfg-msg")}
      </div>
      <div class="lm-card" style="margin-top:1.25rem">
        <h2 class="lm-section-title">Policy versions</h2>
        <div class="lm-inline-actions"><button class="lm-btn" id="cfg-policies" data-variant="ghost">Refresh</button></div>
        <div id="cfg-policy-list" style="margin-top:1rem" class="lm-help">No policies loaded.</div>
        <div class="lm-row" style="margin-top:1.25rem">
          ${field("cfg-type", "Leave type", "text", "annual", "annual")}
          ${field("cfg-version", "Version", "text", "v1", "v1")}
          ${field("cfg-from", "Effective from", "date", "", "")}
        </div>
        <div class="lm-inline-actions"><button class="lm-btn" id="cfg-create">Create unapproved version</button></div>
        ${feedback("cfg-policy-msg")}
      </div>
      <div class="lm-card" style="margin-top:1.25rem">
        <h2 class="lm-section-title">Operations</h2>
        <div class="lm-inline-actions">
          <button class="lm-btn" id="ops-metrics" data-variant="ghost">Load metrics</button>
          <button class="lm-btn" id="ops-outbox" data-variant="ghost">Outbox status</button>
        </div>
        <div id="ops-result" style="margin-top:1rem" class="lm-help"></div>
      </div>
    </section>
  </div>`;

  const bind = (elementId, handler, event = "click") => {
    const el = document.getElementById(elementId);
    if (el) el.addEventListener(event, handler);
  };

  // Navigation
  document.querySelectorAll(".lm-tab").forEach((tab) => {
    tab.onclick = () => {
      document.querySelectorAll(".lm-tab").forEach((t) => t.setAttribute("aria-selected", "false"));
      tab.setAttribute("aria-selected", "true");
      document.querySelectorAll(".lm-panel").forEach((p) => {
        p.hidden = p.id !== `lm-panel-${tab.dataset.tab}`;
      });
    };
  });

  // Identity
  const saveIdentity = (value) => {
    localStorage.setItem("company_agent_identity", JSON.stringify(value));
    show("li-msg", "Identity saved. Reloading…", "success");
    setTimeout(() => location.reload(), 400);
  };

  bind("li-save", () => {
    saveIdentity({
      actor: document.getElementById("li-actor").value.trim(),
      employee: document.getElementById("li-employee").value.trim(),
      roles: document.getElementById("li-roles").value.split(",").map((r) => r.trim()).filter(Boolean),
      team: document.getElementById("li-team").value.trim(),
      independentApprover: document.getElementById("li-independent").value.trim() || undefined,
    });
  });

  bind("li-use-demo", () => {
    const selected = demoIdentities.find((item) => item.id === document.getElementById("li-demo").value);
    if (!selected) return;
    saveIdentity({
      actor: selected.actor,
      employee: selected.employee_id,
      roles: selected.roles,
      team: selected.team_id,
      independentApprover: "demo_reviewer_2",
    });
  });

  // Assistant
  const log = document.getElementById("lm-log");
  const appendMessage = (who, html) => {
    if (log.querySelector(".lm-empty")) log.innerHTML = "";
    const el = document.createElement("div");
    el.className = "lm-msg";
    el.dataset.who = who;
    el.innerHTML = `<div class="lm-msg-label">${who === "employee" ? "You" : "Leave assistant"}</div>${html}`;
    log.appendChild(el);
    log.scrollTop = log.scrollHeight;
    return el;
  };

  const submit = async (payload, messageText, viaOrchestrator) => {
    appendMessage("employee", `<div dir="auto">${escapeHtml(messageText || "Structured request")}</div>`);
    const pending = appendMessage("agent", '<span class="lm-typing"><i></i><i></i><i></i></span>');
    const result = viaOrchestrator
      ? await withLoading("lm-send", () => leaveApi.task(payload, "browser-session"), "lm-compose-msg")
      : await withLoading("lr-submit", () => leaveApi.submit(payload), "lr-msg");
    pending.remove();
    if (!result) return;
    const task = result.task || result;
    const output = task.output || {};
    const data = output.data || {};
    const details = [
      ["Result", output.result],
      ["Decision", output.decision_level],
      ["Request", output.request_id],
      ["Policy", output.policy_version],
      ["Working days", data.working_days],
    ]
      .filter(([, value]) => value !== undefined && value !== null)
      .map(([key, value]) => `<dt>${escapeHtml(key)}</dt><dd>${escapeHtml(String(value))}</dd>`)
      .join("");
    appendMessage(
      "agent",
      `<div><strong>${escapeHtml(String(output.result || task.status || "submitted"))}</strong></div>
       <dl class="lm-kv">${details}</dl>
       <p class="lm-help" dir="auto">${escapeHtml(output.explanation || "")}</p>`
    );
    show(viaOrchestrator ? "lm-compose-msg" : "lr-msg", "Request processed.", "success");
  };

  bind("lm-form", (event) => {
    event.preventDefault();
    const text = document.getElementById("lm-message").value.trim();
    if (!text) {
      show("lm-compose-msg", "Please describe your leave request.", "error");
      return;
    }
    document.getElementById("lm-message").value = "";
    submit({ message: text }, text, true);
  }, "submit");

  bind("lr-submit", () => {
    const payload = {
      leave_type: document.getElementById("lr-type").value.trim() || "annual",
      start_date: document.getElementById("lr-start").value,
      end_date: document.getElementById("lr-end").value,
      reason: document.getElementById("lr-reason").value.trim() || undefined,
    };
    if (!payload.start_date || !payload.end_date) {
      show("lr-msg", "Start and end dates are required.", "error");
      return;
    }
    submit(payload, `Structured request: ${payload.leave_type}, ${payload.start_date} → ${payload.end_date}`);
  });

  // Balance & history
  bind("lb-load", async () => {
    const params = { leave_type: document.getElementById("lb-type").value.trim() || "annual" };
    const employee = document.getElementById("lb-employee").value.trim();
    if (employee) params.employee_id = employee;
    const response = await withLoading("lb-load", () => leaveApi.balance(params), "lb-result");
    if (!response) return;
    const b = response.balance;
    document.getElementById("lb-result").innerHTML = `
      <div class="lm-stats">
        <div class="lm-stat"><span>Available</span><strong>${escapeHtml(String(b.available))}</strong></div>
        <div class="lm-stat" data-tone="clay"><span>Reserved</span><strong>${escapeHtml(String(b.reserved))}</strong></div>
        <div class="lm-stat"><span>Consumed</span><strong>${escapeHtml(String(b.consumed))}</strong></div>
      </div>`;
  });

  bind("lh-load", async () => {
    const response = await withLoading("lh-load", () => leaveApi.requests({}), "lh-list");
    if (!response) return;
    const rows = response.requests || [];
    const list = document.getElementById("lh-list");
    if (!rows.length) {
      list.innerHTML = '<div class="lm-note">No leave requests recorded yet.</div>';
      return;
    }
    list.innerHTML = `<table class="lm-table"><thead><tr><th>Request</th><th>Type</th><th>Dates</th><th>Status</th></tr></thead><tbody>
      ${rows.map((r) => `<tr><td><button class="lm-btn" data-variant="ghost" data-request="${escapeHtml(r.request_id)}">${escapeHtml(r.request_id)}</button></td>
        <td>${escapeHtml(r.type_code)}</td><td>${escapeHtml(r.start_date)} → ${escapeHtml(r.end_date)}</td><td>${badge(r.status)}</td></tr>`).join("")}
      </tbody></table>`;
    list.querySelectorAll("[data-request]").forEach((button) => {
      button.onclick = async () => {
        const [detail, history] = await Promise.all([
          leaveApi.request(button.dataset.request),
          leaveApi.history(button.dataset.request),
        ]);
        document.getElementById("lh-detail").innerHTML = `
          <div class="lm-card" style="box-shadow:none">
            <h2 class="lm-section-title">Decision history · ${escapeHtml(button.dataset.request)}</h2>
            ${history.history.length
              ? `<ul class="lm-list">${history.history.map((h) => `<li><span>${escapeHtml(h.level)}</span><span class="lm-help">${escapeHtml(h.actor)} · ${escapeHtml(h.explanation || "")}</span></li>`).join("")}</ul>`
              : '<div class="lm-help">No decision history recorded.</div>'}
          </div>`;
      };
    });
  });

  // Team availability
  bind("lt-load", async () => {
    const params = {
      team_id: document.getElementById("lt-team").value.trim(),
      start_date: document.getElementById("lt-start").value,
      end_date: document.getElementById("lt-end").value,
    };
    const response = await withLoading("lt-load", () => leaveApi.availability(params), "lt-result");
    if (!response) return;
    const a = response.availability;
    document.getElementById("lt-result").innerHTML = a.configured
      ? `<div class="lm-stats">
           <div class="lm-stat"><span>Team size</span><strong>${escapeHtml(String(a.team_size))}</strong></div>
           <div class="lm-stat"><span>Minimum coverage</span><strong>${escapeHtml(String(a.min_coverage))}</strong></div>
           <div class="lm-stat" data-tone="${a.conflict ? "clay" : ""}"><span>Remaining</span><strong>${escapeHtml(String(a.remaining))}</strong></div>
         </div><div class="lm-note" dir="auto">${escapeHtml(a.reason)}</div>`
      : `<div class="lm-note">${escapeHtml(a.reason)}</div>`;
  });

  // HR review
  bind("hr-load", async () => {
    const response = await withLoading("hr-load", () => leaveApi.reviews(), "hr-list");
    if (!response) return;
    const requests = response.human_review_requests || [];
    const appeals = response.appeals || [];
    if (!requests.length && !appeals.length) {
      document.getElementById("hr-list").innerHTML = '<div class="lm-note">No cases awaiting review.</div>';
      return;
    }
    document.getElementById("hr-list").innerHTML = `
      <table class="lm-table"><thead><tr><th>Case</th><th>Employee</th><th>Status</th><th>Reason</th></tr></thead><tbody>
      ${requests.map((r) => `<tr><td>${escapeHtml(r.request_id)}</td><td>${escapeHtml(r.employee_id)}</td><td>${badge(r.status)}</td><td>${escapeHtml(r.reason || "")}</td></tr>`).join("")}
      ${appeals.map((a) => `<tr><td>${escapeHtml(a.appeal_id)}</td><td>—</td><td>${badge(a.status)}</td><td>${escapeHtml(a.reason)}</td></tr>`).join("")}
      </tbody></table>`;
  });

  bind("hr-decide", async () => {
    const appealId = document.getElementById("hr-appeal").value.trim();
    if (!appealId) {
      show("hr-msg", "Enter an appeal ID.", "error");
      return;
    }
    const payload = {
      decision: document.getElementById("hr-decision").value,
      reason: document.getElementById("hr-reason").value.trim() || "Human review decision",
    };
    if (!window.confirm(`Record ${payload.decision} for ${appealId}?`)) return;
    await withLoading("hr-decide", () => leaveApi.decide(appealId, payload), "hr-msg");
    show("hr-msg", "Decision recorded.", "success");
  });

  // Appeals
  bind("ap-submit", async () => {
    const requestId = document.getElementById("ap-request").value.trim();
    const reason = document.getElementById("ap-reason").value.trim();
    if (!requestId || !reason) {
      show("ap-msg", "Request ID and reason are required.", "error");
      return;
    }
    await withLoading("ap-submit", () => leaveApi.appeal({ request_id: requestId, reason }), "ap-msg");
    show("ap-msg", "Appeal submitted for human review.", "success");
  });

  bind("ap-refresh", async () => {
    const appealId = document.getElementById("ap-request").value.trim();
    if (!appealId) return;
    const response = await withLoading("ap-refresh", () => leaveApi.appealStatus(appealId), "ap-msg");
    if (response) {
      document.getElementById("ap-status").innerHTML = `<div class="lm-note">Status: ${escapeHtml(response.appeal.status)} · Decision: ${escapeHtml(response.appeal.decision || "pending")}</div>`;
    }
  });

  // Config
  const refreshConfig = async () => {
    try {
      const { status: s } = await leaveApi.status();
      document.getElementById("cfg-status").innerHTML = `
        <div class="lm-stats">
          <div class="lm-stat"><span>Mode</span><strong>${escapeHtml(s.autonomy_mode)}</strong></div>
          <div class="lm-stat"><span>Kill switch</span><strong>${escapeHtml(s.kill_switch)}</strong></div>
          <div class="lm-stat" data-tone="${s.autonomous_writes_allowed ? "" : "clay"}"><span>Autonomous writes</span><strong>${s.autonomous_writes_allowed ? "allowed" : "blocked"}</strong></div>
          <div class="lm-stat"><span>Kilo Gateway</span><strong>${s.kilo_configured ? "ready" : "unconfigured"}</strong></div>
        </div>`;
    } catch (err) {
      document.getElementById("cfg-status").textContent = err.message || String(err);
    }
  };
  await refreshConfig();

  bind("cfg-toggle", async () => {
    const payload = {
      mode: document.getElementById("cfg-mode").value,
      kill_switch: document.getElementById("cfg-kill").value,
    };
    if (!window.confirm(`Change autonomous execution to ${payload.mode}?`)) return;
    const response = await withLoading("cfg-toggle", () => leaveApi.autonomy(payload), "cfg-msg");
    if (response) {
      show("cfg-msg", "Autonomy configuration updated.", "success");
      await refreshConfig();
    }
  });

  const refreshPolicies = async () => {
    const response = await withLoading("cfg-policies", () => leaveApi.policies(), "cfg-policy-list");
    if (!response) return;
    const rows = response.policies || [];
    document.getElementById("cfg-policy-list").innerHTML = rows.length
      ? `<table class="lm-table"><thead><tr><th>Type</th><th>Version</th><th>Effective</th><th>Approved</th><th>Source</th></tr></thead><tbody>
          ${rows.map((p) => `<tr><td>${escapeHtml(p.type_code)}</td><td>${escapeHtml(p.version)}</td><td>${escapeHtml(p.effective_from)}</td><td>${p.approved ? badge("APPROVED") : badge("PENDING")}</td><td>${escapeHtml(p.source)}</td></tr>`).join("")}
         </tbody></table>`
      : '<div class="lm-note">No policy versions configured. Real execution remains blocked.</div>';
  };
  await refreshPolicies();

  bind("cfg-create", async () => {
    const payload = {
      type_code: document.getElementById("cfg-type").value.trim(),
      version: document.getElementById("cfg-version").value.trim(),
      effective_from: document.getElementById("cfg-from").value,
      rules: { auto_approve_enabled: true, weekmask: ["mon", "tue", "wed", "thu", "fri"] },
      source: "frontend_configuration",
      approved: false,
    };
    const response = await withLoading("cfg-create", () => leaveApi.createPolicy(payload), "cfg-policy-msg");
    if (response) {
      show("cfg-policy-msg", "Unapproved version created.", "success");
      await refreshPolicies();
    }
  });

  bind("ops-metrics", async () => {
    const response = await withLoading("ops-metrics", () => leaveApi.metrics(), "ops-result");
    if (response) {
      document.getElementById("ops-result").innerHTML = `<pre class="lm-help" dir="auto">${escapeHtml(JSON.stringify(response.metrics, null, 2))}</pre>`;
    }
  });
  bind("ops-outbox", async () => {
    const response = await withLoading("ops-outbox", () => leaveApi.outbox(), "ops-result");
    if (response) {
      document.getElementById("ops-result").innerHTML = `<pre class="lm-help" dir="auto">${escapeHtml(JSON.stringify(response.outbox, null, 2))}</pre>`;
    }
  });
}
