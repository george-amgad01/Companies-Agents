export async function renderEmployeeTaskStats(container) {

    try {

        const response = await fetch("/api/tasks/statistics");
        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error("Could not load task statistics.");
        }

        const stats = data.statistics;

        const cards = [
            ["Total Tasks", stats.total_tasks, "#2563eb"],
            ["Pending", stats.pending_tasks, "#d97706"],
            ["Completed", stats.completed_tasks, "#16a34a"],
            ["Unread", stats.unread_tasks, "#d97706"],
            ["Read", stats.read_tasks, "#0284c7"],
            ["Accepted", stats.accepted_tasks, "#2563eb"],
            ["In Progress", stats.in_progress_tasks, "#0284c7"],
            ["Rejected", stats.rejected_tasks, "#dc2626"],
            ["Overdue", stats.overdue_tasks, "#dc2626"],
            ["Failed Notifications", stats.failed_notifications, "#dc2626"],
            ["Unknown Deadlines", stats.unknown_deadline_tasks, "#d97706"]
        ];

        container.innerHTML = `
            <section style="margin-top:30px;">

                <h2>Employee Task Monitoring</h2>

                <div style="
                    display:grid;
                    grid-template-columns:
                        repeat(auto-fit,minmax(160px,1fr));
                    gap:16px;
                    margin-top:15px;
                ">
                    ${cards.map(([label, value, color]) => `
                        <div style="
                            background:white;
                            padding:20px;
                            border:1px solid #e5e7eb;
                            border-radius:10px;
                            border-left:4px solid ${color};
                        ">
                            <div style="color:#64748b;">
                                ${label}
                            </div>

                            <div style="
                                font-size:30px;
                                font-weight:bold;
                                color:${color};
                                margin-top:8px;
                            ">
                                ${Number(value ?? 0)}
                            </div>
                        </div>
                    `).join("")}
                </div>

            </section>
        `;

    } catch (error) {

        container.textContent =
            "Could not load employee task statistics: "
            + error.message;
    }
}