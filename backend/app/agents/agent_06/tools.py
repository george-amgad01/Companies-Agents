"""Email notification tools for Agent 06."""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Any

from dotenv import load_dotenv

# Load environment variables from the backend .env file
load_dotenv()

logger = logging.getLogger(__name__)

TOOLS: list[dict[str, Any]] = []


def _get_smtp_settings() -> dict[str, Any]:
    """Load SMTP configuration from environment variables."""

    return {
        "host": os.getenv("SMTP_HOST", "smtp.gmail.com"),
        "port": int(os.getenv("SMTP_PORT", "587")),
        "email": os.getenv("SMTP_EMAIL"),
        "password": os.getenv("SMTP_PASSWORD"),
    }


def _send_email(
    recipient: str,
    subject: str,
    body: str,
) -> dict[str, Any]:
    """Send an email using the configured SMTP server."""

    if not recipient or "@" not in recipient:
        return {
            "success": False,
            "message": "Invalid employee email address.",
        }

    try:
        settings = _get_smtp_settings()
    except ValueError:
        return {
            "success": False,
            "message": "Invalid SMTP port configuration.",
        }

    if not settings["email"] or not settings["password"]:
        return {
            "success": False,
            "message": "Email service is not configured.",
        }

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings["email"]
    message["To"] = recipient
    message.set_content(body)

    try:
        with smtplib.SMTP(
            settings["host"],
            settings["port"],
            timeout=20,
        ) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()

            server.login(
                settings["email"],
                settings["password"],
            )

            server.send_message(message)

        return {
            "success": True,
            "message": "Email sent successfully.",
        }

    except (smtplib.SMTPException, OSError) as exc:
        logger.exception("Email sending failed")
        return {
            "success": False,
            "message": f"Email sending failed: {exc}",
        }


def send_task_email(
    employee_name: str,
    employee_email: str,
    task_title: str,
    deadline: str | None = None,
    task_url: str | None = None,
) -> dict[str, Any]:
    """Send a new task notification to an employee."""

    if not employee_name or not task_title:
        return {
            "success": False,
            "message": "Employee name and task title are required.",
        }

    body = f"""Hello {employee_name},

A new task has been assigned to you.

Task: {task_title}
Deadline: {deadline or "Not specified"}

Open your task:
{task_url or "Task link is not available."}

Please review your task and update its status.

Best regards,
Company Agent Platform
"""

    return _send_email(
        recipient=employee_email,
        subject=f"New Task Assigned: {task_title}",
        body=body,
    )


def send_task_reminder_email(
    employee_name: str,
    employee_email: str,
    task_title: str,
    deadline: str,
    task_url: str | None = None,
) -> dict[str, Any]:
    """Send a reminder about an approaching task deadline."""

    if not employee_name or not task_title or not deadline:
        return {
            "success": False,
            "message": "Employee name, task title and deadline are required.",
        }

    body = f"""Hello {employee_name},

This is a reminder about your assigned task.

Task: {task_title}
Deadline: {deadline}

Open your task:
{task_url or "Task link is not available."}

Please review the task and update its status.

Best regards,
Company Agent Platform
"""

    return _send_email(
        recipient=employee_email,
        subject=f"Task Deadline Reminder: {task_title}",
        body=body,
    )


def list_tools() -> list[dict[str, Any]]:
    """Return registered Agent 06 tools."""
    return list(TOOLS)