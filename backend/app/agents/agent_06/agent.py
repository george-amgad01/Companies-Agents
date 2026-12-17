"""Meeting Intelligence Agent (agent_06) implementation.

The agent performs real transcript analysis through the platform's exclusive
Kilo Gateway integration. When the gateway is not configured it reports
``not_configured`` truthfully — it never fabricates a successful analysis.
"""

from __future__ import annotations

import json
from typing import Any, Dict

from pydantic import ValidationError

from app.agents.base.base_agent import BaseAgent
from app.agents.agent_06.schemas import MeetingAnalysisOutput, MeetingInput
from app.integrations.kilo_gateway import get_kilo_client
from app.repositories.meeting_repository import save_meeting

SYSTEM_PROMPT = """
You are a professional Meeting Intelligence assistant.

Analyze the provided meeting transcript.

Return ONLY valid JSON with this exact structure:

{
  "summary": "Meeting summary",
  "decisions": [
    {
      "description": "Explicitly stated decision",
      "evidence": "Supporting transcript text"
    }
  ],
  "action_items": [
    {
      "title": "Task description",
      "employee_name": "Employee name or null",
      "deadline": "Deadline as stated or null",
      "confidence": "high, medium, or low",
      "evidence": "Supporting transcript text"
    }
  ]
}

Rules:
1. Never invent decisions or action items.
2. Extract only explicit tasks and commitments.
3. Never guess an employee name.
4. Use null when the employee is unclear.
5. Use null when no deadline is stated.
6. Do not convert relative deadlines into dates without an established
   meeting date.
7. Every decision and task must have supporting evidence.
8. Exclude ambiguous commitments.
9. Use an empty list when no decisions or tasks exist.
10. Return JSON only, without Markdown or explanations.
"""


class Agent06(BaseAgent):
    """Meeting Intelligence and employee task tracking agent."""

    agent_id = "agent_06"
    name = "Meeting"
    description = (
        "Analyzes meeting transcripts, extracts decisions and action items, "
        "persists the analysis, and enables employee task creation, "
        "notification and status tracking through the orchestrator."
    )
    agent_type = None
    status = "registered"
    implementation_status = "ready"
    registration_status = "registered"

    capabilities = [
        "meeting_summarization",
        "decision_extraction",
        "action_item_extraction",
        "task_assignment_extraction",
        "employee_task_creation",
        "email_notifications",
        "task_status_tracking",
        "employee_comments",
        "admin_task_statistics",
    ]

    input_schema: Dict[str, Any] = {
        "required": ["transcript"],
        "properties": {
            "transcript": {"type": "string"},
            "employee_emails": {"type": "object"},
        },
    }
    output_schema: Dict[str, Any] = {
        "required": ["summary", "decisions", "action_items"]
    }
    permission_requirements: list[str] = []
    execution_interface = "orchestrator_dispatch"

    def validate_input(self, input: Dict[str, Any]) -> bool:
        if not isinstance(input, dict):
            return False
        try:
            MeetingInput.model_validate(input)
            return True
        except ValidationError:
            return False

    def execute(self, input: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze a meeting transcript using the Kilo Gateway."""
        if not self.validate_input(input):
            return self.report_error(
                ValueError("Invalid input. A non-empty transcript is required.")
            )

        meeting_input = MeetingInput.model_validate(input)
        client = get_kilo_client()

        if not client.is_configured():
            return {
                "agent_id": self.agent_id,
                "result": "not_configured",
                "message": "Kilo Gateway is not configured.",
                "implemented": False,
            }

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": meeting_input.transcript},
        ]
        response = client.chat(
            messages=messages,
            temperature=0.0,
            max_tokens=2500,
        )

        if response.get("status") != "success":
            return {
                "agent_id": self.agent_id,
                "result": response.get("status", "error"),
                "message": response.get(
                    "message", "Meeting analysis could not be completed."
                ),
                "implemented": False,
            }

        content = response.get("content")
        if not isinstance(content, str) or not content.strip():
            return self.report_error(
                ValueError("Kilo Gateway returned empty content.")
            )

        try:
            cleaned = content.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0].strip()
            validated = MeetingAnalysisOutput.model_validate(
                json.loads(cleaned)
            )
        except (json.JSONDecodeError, ValidationError, IndexError) as exc:
            return self.report_error(
                ValueError(f"Invalid Meeting Analysis response: {exc}")
            )

        analysis_data = validated.model_dump()

        meeting_id = None
        meeting_save_error = None
        try:
            meeting_id = save_meeting(
                transcript=meeting_input.transcript,
                analysis=analysis_data,
            )
        except Exception as exc:
            meeting_save_error = str(exc)

        return {
            "agent_id": self.agent_id,
            "result": "success",
            "implemented": True,
            "analysis": analysis_data,
            "meeting_id": meeting_id,
            "meeting_saved": meeting_id is not None,
            "meeting_save_error": meeting_save_error,
            "provider": "kilo_gateway",
            "model": response.get("model"),
        }
