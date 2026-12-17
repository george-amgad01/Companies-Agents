/* Employee task monitoring cards for the dashboard. */

const STAT_CARDS = [
  ["Total Tasks", "total_tasks", "#2563eb"],
  ["Pending", "pending_tasks", "#d97706"],
  ["Completed", "completed_tasks", "#16a34a"],
  ["Unread", "unread_tasks", "#d97706"],
  ["Read", "read_tasks", "#0284c7"],
  ["Accepted", "accepted_tasks", "#2563eb"],
  ["In Progress", "in_progress_tasks", "#0284c7"],
  ["Rejected", "rejected_tasks", "#dc2626"],
  ["Overdue", "overdue_tasks", "#dc2626"],
  ["Failed Notifications", "failed_notifications", "#dc2626"],
  ["Unknown Deadlines", "unknown_deadline_tasks", "#d97706"],
];

export async function renderEmployeeTaskStats(container) {
  try {
    const response = await fetch("/api/tasks/statistics");
    const data = await response.json();
    if (!response.ok || !data.success) {
      throw new Error("Could not load task statistics.");
    }

    const stats = data.statistics;
    container.innerHTML = `
      <section style="margin-top:30px;">
        <h2 class="section-title">Employee Task Monitoring</h2>
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:16px;margin-top:15px;">
          ${STAT_CARDS.map(
            ([label, key, color]) => `
            <div class="stat-card" style="border-left:4px solid ${color};">
              <div class="label">${label}</div>
              <div class="value" style="color:${color};">${Number(stats[key] ?? 0)}</div>
            </div>`
          ).join("")}
        </div>
      </section>
    `;
  } catch (error) {
    container.textContent = `Could not load employee task statistics: ${error.message}`;
  }
}
