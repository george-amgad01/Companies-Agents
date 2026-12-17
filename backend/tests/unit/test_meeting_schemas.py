"""Schema validation tests for the Meeting Agent."""

from __future__ import annotations

import os
import sys

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_06.schemas import (
    ActionItem,
    Decision,
    MeetingAnalysisOutput,
    MeetingInput,
)


def test_meeting_input_requires_transcript():
    with pytest.raises(ValidationError):
        MeetingInput()
    with pytest.raises(ValidationError):
        MeetingInput(transcript="")


def test_meeting_input_accepts_employee_emails():
    payload = MeetingInput(
        transcript="A meeting.", employee_emails={"Ahmed": "a@example.com"}
    )
    assert payload.employee_emails == {"Ahmed": "a@example.com"}


def test_decision_requires_description_and_evidence():
    with pytest.raises(ValidationError):
        Decision(description="A decision", evidence="")
    assert Decision(description="A decision", evidence="Because.").evidence == "Because."


def test_action_item_requires_valid_confidence():
    base = {"title": "Task", "evidence": "Evidence."}
    ActionItem(**base, confidence="high")
    with pytest.raises(ValidationError):
        ActionItem(**base, confidence="certain")


def test_action_item_optional_fields_default_to_none():
    item = ActionItem(title="Task", evidence="Evidence.", confidence="low")
    assert item.employee_name is None
    assert item.deadline is None


def test_analysis_output_requires_all_sections():
    with pytest.raises(ValidationError):
        MeetingAnalysisOutput.model_validate({"summary": "Only a summary."})


def test_analysis_output_validates_nested_items():
    payload = {
        "summary": "Summary.",
        "decisions": [{"description": "Decision.", "evidence": "Evidence."}],
        "action_items": [
            {
                "title": "Task",
                "confidence": "medium",
                "evidence": "Evidence.",
            }
        ],
    }
    output = MeetingAnalysisOutput.model_validate(payload)
    assert output.action_items[0].confidence == "medium"
    assert output.decisions[0].description == "Decision."
