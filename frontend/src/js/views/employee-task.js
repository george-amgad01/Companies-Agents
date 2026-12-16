const API_URL = "/api";

export async function renderEmployeeTask(outlet, taskId) {

    const transitions = {
        "Unread": ["Read"],
        "Read": ["Accepted", "Rejected"],
        "Accepted": ["In Progress"],
        "In Progress": ["Completed"],
        "Completed": [],
        "Rejected": []
    };

    const taskUrl =
        `${API_URL}/tasks/${encodeURIComponent(taskId)}`;

    try {

        const response = await fetch(taskUrl);
        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(
                data.message || "Task not found."
            );
        }

        const task = data.task;

        if (task.task_type !== "employee_action_item") {
            throw new Error("Invalid employee task.");
        }

        // Automatically mark the task as Read
        if (task.employee_status === "Unread") {

            const readResponse = await fetch(
                `${taskUrl}/status`,
                {
                    method: "PATCH",
                    headers: {
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify({
                        status: "Read"
                    })
                }
            );

            const readData = await readResponse.json();

            if (!readResponse.ok || !readData.success) {
                throw new Error(
                    readData.message || "Could not read task."
                );
            }

            Object.assign(task, readData.task);
        }

        const allowedStatuses =
            transitions[task.employee_status] || [];

        outlet.innerHTML = `
            <div style="max-width:700px;margin:30px auto;">

                <h1>Employee Task</h1>

                <p><strong>Task:</strong>
                    <span id="employee-task-title"></span>
                </p>

                <p><strong>Employee:</strong>
                    <span id="employee-task-name"></span>
                </p>

                <p><strong>Deadline:</strong>
                    <span id="employee-task-deadline"></span>
                </p>

                <p><strong>Current Status:</strong>
                    <span id="employee-task-status"></span>
                </p>

                <hr>

                <form id="employee-task-form">

                    <label>Update Status</label>

                    <select id="new-status"
                        style="display:block;width:100%;
                        padding:10px;margin:10px 0;">
                    </select>

                    <label>Comment</label>

                    <textarea id="employee-comment"
                        rows="4"
                        placeholder="Write your comment..."
                        style="display:block;width:100%;
                        padding:10px;margin:10px 0;">
                    </textarea>

                    <button type="submit" id="submit-response">
                        Submit Response
                    </button>

                </form>

                <p id="response-message"></p>

            </div>
        `;

        document.getElementById(
            "employee-task-title"
        ).textContent = task.title || "";

        document.getElementById(
            "employee-task-name"
        ).textContent = task.employee_name || "Not assigned";

        document.getElementById(
            "employee-task-deadline"
        ).textContent =
            task.normalized_deadline ||
            task.deadline ||
            "Not specified";

        document.getElementById(
            "employee-task-status"
        ).textContent = task.employee_status;

        const select =
            document.getElementById("new-status");

        for (const status of allowedStatuses) {

            const option = document.createElement("option");

            option.value = status;
            option.textContent = status;

            select.appendChild(option);
        }

        const form =
            document.getElementById("employee-task-form");

        const message =
            document.getElementById("response-message");

        // Completed or rejected tasks cannot be updated
        if (allowedStatuses.length === 0) {

            form.hidden = true;

            message.textContent =
                "This task is closed.";

            return;
        }

        form.addEventListener("submit", async (event) => {

            event.preventDefault();

            const button =
                document.getElementById("submit-response");

            button.disabled = true;

            try {

                const result = await fetch(
                    `${taskUrl}/status`,
                    {
                        method: "PATCH",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({
                            status: select.value,
                            comment: document.getElementById(
                                "employee-comment"
                            ).value
                        })
                    }
                );

                const resultData = await result.json();

                if (!result.ok || !resultData.success) {
                    throw new Error(
                        resultData.message || "Update failed."
                    );
                }

                alert("Task updated successfully.");

                await renderEmployeeTask(outlet, taskId);

            } catch (error) {

                message.textContent = error.message;
                message.style.color = "red";

            } finally {

                button.disabled = false;
            }
        });

    } catch (error) {

        outlet.textContent = error.message;
    }
}