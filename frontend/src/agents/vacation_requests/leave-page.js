/* Agent 02 — Leave Management page (Vanilla JS, no framework). */
import { leaveApi } from "./api.js";
import { escapeHtml } from "../../js/components/status-badge.js";
import "./styles.css";

const TABS = [
  ["assistant", "Leave assistant"],
  ["history", "Balance & history"],
  ["team", "Team availability"],
  ["reviews", "HR review"],
  ["config", "Policy & autonomy"],
];

function identity() {
  try {
    return JSON.parse(localStorage.getItem("company_agent_identity") || "null") || {};
  } catch (_) {
    return {};
  }
}

function panel(title, body) {
  return `<section class="card leave-card"><h2 class="section-title">${escapeHtml(title)}</h2>${body}</section>`;
}

function feedback(id) {
  return `<div id="${id}" class="leave-feedback" aria-live="polite"></div>`;
}

function show(id, message, kind = "") {
  const el = document.getElementById(id);
  if (el) {
    el.textContent = message;
    el.dataset.kind = kind;
  }
}

export async function renderLeavePage(outlet, catalog, directory) {
  const agent = (catalog || []).find((a) => a.directory === directory);
  const current = identity();
  outlet.innerHTML = `
    <div class="page-head">
      <div>
        <h1>Leave Management</h1>
        <div class="subtitle">${escapeHtml(agent ? agent.agent_id : "agent_02")} · Autonomous, policy-bounded leave handling</div>
      </div>
    </div>

    ${panel(
      "Your identity (development)",
      `<p class="muted">Protected leave endpoints require an authenticated principal. In development mode the platform accepts explicit identity fields; production requires a signed bearer token from the identity provider.</p>
       <div class="leave-grid">
         <label>Actor <input id="li-actor" value="${escapeHtml(current.actor || "")}" placeholder="emp-1"></label>
         <label>Employee ID <input id="li-employee" value="${escapeHtml(current.employee || "")}" placeholder="emp-1"></label>
         <label>Roles <input id="li-roles" value="${escapeHtml((current.roles || ["employee"]).join(","))}" placeholder="employee,hr_operator"></label>
         <label>Team <input id="li-team" value="${escapeHtml(current.team || "")}" placeholder="team-a"></label>
       </div>
       <button class="btn" id="li-save">Save identity</button> ${feedback("li-msg")}`
    )}

    <nav class="leave-tabs" aria-label="Leave management sections">
      ${TABS.map(([key, label]) => `<button class="leave-tab" data-tab="${key}">${escapeHtml(label)}</button>`).join("")}
    </nav>

    <div id="leave-panel-assistant" class="leave-panel">
      ${panel(
        "Request leave",
        `<div class="leave-grid">
           <label>Leave type <input id="lr-type" value="annual"></label>
           <label>Start date <input id="lr-start" type="date"></label>
           <label>End date <input id="lr-end" type="date"></label>
         </div>
         <label>Message (optional) <textarea id="lr-message" rows="2" placeholder="I need annual leave next week"></textarea></label>
         <button class="btn" id="lr-submit">Submit request</button>
         ${feedback("lr-msg")}
         <div id="lr-result" class="result-panel empty">No decision yet.</div>`
      )}
    </div>

    <div id="leave-panel-history" class="leave-panel" hidden>
      ${panel(
        "Leave balance",
        `<div class="leave-grid">
           <label>Employee (HR only) <input id="lb-employee" placeholder="leave blank for self"></label>
           <label>Leave type <input id="lb-type" value="annual"></label>
         </div>
         <button class="btn" id="lb-load">Load balance</button>
         <div id="lb-result" class="result-panel empty">No balance loaded.</div>`
      )}
      ${panel(
        "My requests",
        `<button class="btn" id="lh-load">Load requests</button>
         <div id="lh-list" class="result-panel empty">No requests loaded.</div>
         <div id="lh-history" class="result-panel empty">Select a request to see its decision history.</div>`
      )}
    </div>

    <div id="leave-panel-team" class="leave-panel" hidden>
      ${panel(
        "Team availability",
        `<div class="leave-grid">
           <label>Team <input id="lt-team" placeholder="team-a"></label>
           <label>From <input id="lt-start" type="date"></label>
           <label>To <input id="lt-end" type="date"></label>
         </div>
         <button class="btn" id="lt-load">Check coverage</button>
         <div id="lt-result" class="result-panel empty">No coverage data loaded.</div>`
      )}
    </div>

    <div id="leave-panel-reviews" class="leave-panel" hidden>
      ${panel(
        "Human-review queue",
        `<button class="btn" id="hr-load">Load queue (HR only)</button>
         <div id="hr-list" class="result-panel empty">No queue loaded.</div>
         <div class="leave-grid">
           <label>Appeal ID <input id="hr-appeal" placeholder="app_..."></label>
           <label>Decision <select id="hr-decision"><option value="approve">approve</option><option value="reject">reject</option></select></label>
           <label>Reason <input id="hr-reason"></label>
         </div>
         <button class="btn" id="hr-decide">Record decision</button> ${feedback("hr-msg")}`
      )}
    </div>

    <div id="leave-panel-config" class="leave-panel" hidden>
      ${panel(
        "Autonomy status",
        `<div id="cfg-status" class="result-panel empty">No status loaded.</div>
         <div class="leave-grid">
           <label>Mode <select id="cfg-mode"><option>simulation</option><option>shadow</option><option>limited</option><option>controlled</option><option>off</option></select></label>
           <label>Kill switch <select id="cfg-kill"><option value="off">off</option><option value="on">on</option></select></label>
         </div>
         <button class="btn" id="cfg-toggle">Update (HR admin + independent approval)</button> ${feedback("cfg-msg")}`
      )}
      ${panel(
        "Policy versions",
        `<button class="btn" id="cfg-policies">Load policies</button>
         <div id="cfg-policy-list" class="result-panel empty">No policies loaded.</div>
         <div class="leave-grid">
           <label>Type <input id="cfg-type" value="annual"></label>
           <label>Version <input id="cfg-version" value="v1"></label>
           <label>Effective from <input id="cfg-from" type="date"></label>
         </div>
         <button class="btn" id="cfg-create">Create policy version</button> ${feedback("cfg-policy-msg")}`
      )}
    </div>
  `;

  const bind = (id, handler) => {
    const el = document.getElementById(id);
    if (el) el.onclick = handler;
  };

  document.querySelectorAll(".leave-tab").forEach((tab) => {
    tab.onclick = () => {
      document.querySelectorAll(".leave-tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      document.querySelectorAll(".leave-panel").forEach((p) => {
        p.hidden = p.id !== `leave-panel-${tab.dataset.tab}`;
      });
    };
  });
  const firstTab = document.querySelector(".leave-tab");
  if (firstTab) firstTab.click();

  bind("li-save", () => {
    const roles = document.getElementById("li-roles").value.split(",").map((r) => r.trim()).filter(Boolean);
    localStorage.setItem(
      "company_agent_identity",
      JSON.stringify({
        actor: document.getElementById("li-actor").value.trim(),
        employee: document.getElementById("li-employee").value.trim(),
        roles,
        team: document.getElementById("li-team").value.trim(),
      })
    );
    show("li-msg", "Identity saved for this browser.", "success");
  });

  bind("lr-submit", async () => {
    show("lr-msg", "Submitting…");
    try {
      const payload = {
        leave_type: document.getElementById("lr-type").value.trim() || "annual",
        start_date: document.getElementById("lr-start").value,
        end_date: document.getElementById("lr-end").value,
        reason: document.getElementById("lr-message").value.trim() || undefined,
      };
      const { task } = await leaveApi.submit(payload);
      const output = task.output || {};
      show("lr-msg", `Decision: ${output.result || task.status}`, "success");
      const result = document.getElementById("lr-result");
      result.classList.remove("empty");
      result.innerHTML = `
        <div><strong>Result:</strong> ${escapeHtml(output.result || "")}</div>
        <div><strong>Decision level:</strong> ${escapeHtml(output.decision_level || "")}</div>
        <div><strong>Request ID:</strong> ${escapeHtml(output.request_id || "")}</div>
        <div><strong>Policy version:</strong> ${escapeHtml(output.policy_version || "")}</div>
        <div><strong>Explanation:</strong> ${escapeHtml(output.explanation || "")}</div>`;
    } catch (err) {
      show("lr-msg", err.message || String(err), "error");
    }
  });

  bind("lb-load", async () => {
    try {
      const params = { leave_type: document.getElementById("lb-type").value.trim() || "annual" };
      const employee = document.getElementById("lb-employee").value.trim();
      if (employee) params.employee_id = employee;
      const { balance } = await leaveApi.balance(params);
      const el = document.getElementById("lb-result");
      el.classList.remove("empty");
      el.textContent = `Available ${balance.available} · Reserved ${balance.reserved} · Consumed ${balance.consumed}`;
    } catch (err) {
      show("lb-result", err.message || String(err), "error");
    }
  });

  bind("lh-load", async () => {
    try {
      const { requests } = await leaveApi.requests({});
      const list = document.getElementById("lh-list");
      list.classList.remove("empty");
      if (!requests.length) {
        list.textContent = "No leave requests found.";
        return;
      }
      list.innerHTML = requests
        .map(
          (r) =>
            `<button class="leave-request-link" data-id="${escapeHtml(r.request_id)}">${escapeHtml(r.request_id)} · ${escapeHtml(r.status)} · ${escapeHtml(r.start_date)} → ${escapeHtml(r.end_date)}</button>`
        )
        .join("");
      list.querySelectorAll(".leave-request-link").forEach((button) => {
        button.onclick = async () => {
          const { history } = await leaveApi.history(button.dataset.id);
          const panelEl = document.getElementById("lh-history");
          panelEl.classList.remove("empty");
          panelEl.innerHTML = history.length
            ? history.map((h) => `<div>${escapeHtml(h.level)} · ${escapeHtml(h.actor)} · ${escapeHtml(h.explanation || "")}</div>`).join("")
            : "No decision history recorded.";
        };
      });
    } catch (err) {
      show("lh-list", err.message || String(err), "error");
    }
  });

  bind("lt-load", async () => {
    try {
      const { availability } = await leaveApi.availability({
        team_id: document.getElementById("lt-team").value.trim(),
        start_date: document.getElementById("lt-start").value,
        end_date: document.getElementById("lt-end").value,
      });
      const el = document.getElementById("lt-result");
      el.classList.remove("empty");
      el.textContent = availability.configured
        ? `Team size ${availability.team_size} · minimum coverage ${availability.min_coverage} · remaining ${availability.remaining} · conflict: ${availability.conflict}`
        : availability.reason;
    } catch (err) {
      show("lt-result", err.message || String(err), "error");
    }
  });

  bind("hr-load", async () => {
    try {
      const { human_review_requests, appeals } = await leaveApi.reviews();
      const el = document.getElementById("hr-list");
      el.classList.remove("empty");
      el.innerHTML =
        `<div>Review requests: ${human_review_requests.length}</div>` +
        appeals.map((a) => `<div>${escapeHtml(a.appeal_id)} · ${escapeHtml(a.status)}</div>`).join("");
    } catch (err) {
      show("hr-list", err.message || String(err), "error");
    }
  });

  bind("hr-decide", async () => {
    try {
      await leaveApi.decide(document.getElementById("hr-appeal").value.trim(), {
        decision: document.getElementById("hr-decision").value,
        reason: document.getElementById("hr-reason").value.trim() || "Human decision",
      });
      show("hr-msg", "Decision recorded.", "success");
    } catch (err) {
      show("hr-msg", err.message || String(err), "error");
    }
  });

  bind("cfg-status", null);
  try {
    const { status } = await leaveApi.status();
    const el = document.getElementById("cfg-status");
    el.classList.remove("empty");
    el.textContent = `Mode ${status.autonomy_mode} · kill switch ${status.kill_switch} · autonomous writes ${status.autonomous_writes_allowed} · Kilo ${status.kilo_configured}`;
  } catch (err) {
    show("cfg-status", err.message || String(err), "error");
  }

  bind("cfg-toggle", async () => {
    try {
      await leaveApi.autonomy({
        mode: document.getElementById("cfg-mode").value,
        kill_switch: document.getElementById("cfg-kill").value,
      });
      show("cfg-msg", "Autonomy configuration updated.", "success");
    } catch (err) {
      show("cfg-msg", err.message || String(err), "error");
    }
  });

  bind("cfg-policies", async () => {
    try {
      const { policies } = await leaveApi.policies();
      const el = document.getElementById("cfg-policy-list");
      el.classList.remove("empty");
      el.innerHTML = policies.length
        ? policies.map((p) => `<div>${escapeHtml(p.type_code)} · ${escapeHtml(p.version)} · approved: ${p.approved} · ${escapeHtml(p.source)}</div>`).join("")
        : "No policy versions configured. Agent 02 will not autonomously approve without an approved policy.";
    } catch (err) {
      show("cfg-policy-list", err.message || String(err), "error");
    }
  });

  bind("cfg-create", async () => {
    try {
      await leaveApi.createPolicy({
        type_code: document.getElementById("cfg-type").value.trim(),
        version: document.getElementById("cfg-version").value.trim(),
        effective_from: document.getElementById("cfg-from").value,
        rules: { auto_approve_enabled: true, weekmask: ["mon", "tue", "wed", "thu", "fri"] },
        source: "frontend_configuration",
        approved: false,
      });
      show("cfg-policy-msg", "Policy version created (unapproved).", "success");
    } catch (err) {
      show("cfg-policy-msg", err.message || String(err), "error");
    }
  });
}
