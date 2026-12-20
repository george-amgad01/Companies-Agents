/* Application boot and hash-based routing.
   Routes:
     #/                    -> Dashboard
     #/orchestrator        -> Central Orchestrator
     #/agents/<directory>  -> Dedicated agent page
*/

import { api } from "./api/api.js";
import { buildNav, setActiveNav } from "./components/nav.js";
import { renderDashboard } from "./views/dashboard.js";
import { renderAgentPage } from "./views/agent-page.js";
import { renderCustomerComplaintsPage } from "../agents/customer_complaints/page.js";
import { renderOrchestrator } from "./views/orchestrator.js";
import { renderCvRolePage } from "../agents/cv_role/cv-role-page.js";
import { renderLeavePage } from "../agents/vacation_requests/leave-page.js";
import { renderEmployeeTask } from "./views/employee-task.js";

// Dedicated agent pages keyed by directory (other agents add entries here).
const AGENT_PAGES = {
  customer_complaints: renderCustomerComplaintsPage,
  vacation_requests: renderLeavePage,
};

let catalog = [];

function currentPath() {
  const raw = (location.hash || "#/").replace(/^#/, "");
  return raw || "/";
}

function setStatus(text, kind = "idle") {
  const el = document.getElementById("footer-status");
  if (!el) return;
  el.textContent = text;
  el.dataset.kind = kind;
}

async function loadHealth() {
  try {
    const h = await api.getHealth();
    setStatus(
      `Health: ${h.status} · agents ${h.agents_ready}/${h.agents_registered} · AI: ${h.kilo_gateway}`,
      "ok"
    );
  } catch (err) {
    setStatus("Backend unreachable — is Flask running on :5000?", "error");
  }
}

async function route() {
  const path = currentPath();
  const outlet = document.getElementById("app-outlet");
  if (!outlet) return;
  setActiveNav(path);
  outlet.innerHTML = '<div class="loading"></div>';

  const taskMatch = path.match(/^\/tasks\/([^/]+)$/);

  if (taskMatch) {
    await renderEmployeeTask(outlet, decodeURIComponent(taskMatch[1]));
  } else if (path === "/" || path === "") {
    await renderDashboard(outlet, catalog);
  } else if (path === "/orchestrator") {
    await renderOrchestrator(outlet, catalog);
  } else if (path === "/agents/cv_role") {
    await renderCvRolePage(outlet, catalog);
  } else {
    const m = path.match(/^\/agents\/([^/]+)$/);
    if (m) {
      const directory = decodeURIComponent(m[1]);
      const renderPage = AGENT_PAGES[directory] || renderAgentPage;
      await renderPage(outlet, catalog, directory);
    } else {
      location.hash = "#/";
    }
  }
  window.scrollTo(0, 0);
}

async function boot() {
  try {
    const data = await api.listAgents();
    catalog = data.agents || [];
  } catch (err) {
    catalog = [];
    setStatus("Backend unreachable — is Flask running on :5000?", "error");
  }
  buildNav(catalog);
  await loadHealth();
  setInterval(loadHealth, 15000);

  window.addEventListener("hashchange", route);
  await route();
}

boot();