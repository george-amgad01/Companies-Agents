/* Status badge helper. */

export function statusKind(status) {
  switch (status) {
    case "ready":
    case "completed":
      return "ready";
    case "pending_configuration":
    case "pending":
    case "submitted":
    case "running":
      return "pending";
    case "failed":
    case "unavailable":
      return "unavailable";
    case "awaiting_approval":
      return "awaiting";
    default:
      return "registered";
  }
}

export function statusBadge(status) {
  const kind = statusKind(status);
  const label = String(status == null ? "unknown" : status).replace(/_/g, " ");
  return `<span class="status-badge status-${kind}">${escapeHtml(label)}</span>`;
}

export function escapeHtml(text) {
  if (text == null) return "";
  return String(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}