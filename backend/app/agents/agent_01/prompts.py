"""Prompts for the Email Agent's Kilo Gateway calls."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.agents.agent_01.schemas import EmailInput

SYSTEM_PROMPT = """You are the Email Agent of a company automation platform.
You read one email and return a structured analysis.

Rules:
- Use only information that appears in the email. Never invent names, dates,
  amounts, deadlines or actions.
- Write the summary in the same language as the email (English or Arabic).
- A deadline is a real date or time window mentioned in the email. Do not
  convert vague wording ("soon", "ASAP") into a date.
- Priority must follow this rubric:
  CRITICAL: immediate action, serious problem, or a deadline within 24 hours.
  HIGH: important request, upcoming deadline, important project or business mail.
  MEDIUM: normal work communication, meetings, updates, follow-ups without urgency.
  LOW: newsletters, announcements, promotions, informational mail with no action.
- The word "urgent" alone is not evidence of high priority. Judge from the
  deadline, the requested action, the sender and the business impact.
- Reply with ONE JSON object and nothing else. No prose, no code fences.

JSON shape:
{
  "summary": "2-3 sentence summary",
  "main_topic": "short topic label",
  "key_points": ["point", "point"],
  "deadlines": [{"text": "phrase from the email", "date": "YYYY-MM-DD or null"}],
  "required_action": "what the reader must do, or null",
  "reply_required": true,
  "priority_level": "CRITICAL | HIGH | MEDIUM | LOW",
  "priority_reason": "one or two sentences citing the evidence",
  "confidence": 0.0,
  "language": "en | ar"
}"""


def build_user_prompt(email: EmailInput, reference: datetime) -> str:
    """Render the single-email user message."""
    return (
        f"Current date and time (UTC): {reference.isoformat()}\n"
        f"From: {email.sender_name or ''} <{email.sender}>\n"
        f"To: {email.recipient or 'unknown'}\n"
        f"Received: {email.received_at.isoformat() if email.received_at else 'unknown'}\n"
        f"Subject: {email.subject}\n"
        f"Body:\n{email.body}\n\n"
        "Analyse this email and return the JSON object described in the system prompt."
    )


def build_messages(email: EmailInput, reference: datetime) -> list[dict[str, Any]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(email, reference)},
    ]
