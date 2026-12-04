/* Sidebar navigation built from the authoritative agent catalog. */

export function buildNav(catalog) {
  const sidebar = document.getElementById("app-sidebar");
  if (!sidebar) return;

  const agentLinks = catalog
    .map(
      (a) => `
      <a href="#${a.route}" class="nav-link nav-agent" data-path="${a.route}">
        <span class="nav-dot status-${statusKind(a.implementation_status)}"></span>
        ${escapeHtml(a.display_name)}
      </a>`
    )
    .join("");

  sidebar.innerHTML = `
    <div class="nav-section">
      <a href="#/" class="nav-link" data-path="/">Dashboard</a>
      <a href="#/orchestrator" class="nav-link" data-path="/orchestrator">Orchestrator</a>
    </div>
    <div class="nav-section">
      <div class="nav-label">Agents</div>
      ${agentLinks}
    </div>
  `;
}

export function setActiveNav(path) {
  const links = document.querySelectorAll(".app-sidebar .nav-link");
  links.forEach((link) => {
    const p = link.dataset.path;
    let active = false;
    if (p === "/") active = path === "/" || path === "";
    else if (p === "/orchestrator") active = path === "/orchestrator";
    else active = path === p;
    link.classList.toggle("active", active);
  });
}

function statusKind(status) {
  if (status === "ready") return "ready";
  if (status === "pending_configuration") return "pending";
  if (status === "failed") return "unavailable";
  return "registered";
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