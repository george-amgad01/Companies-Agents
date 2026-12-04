"""Unit tests for Agent 03 (Customer Complaints) Pydantic schemas."""

from __future__ import annotations

import os
import sys

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_03.schemas import (
    MAX_MESSAGE_LENGTH,
    Agent03Input,
    format_validation_error,
)


def test_valid_submit_input():
    item = Agent03Input(
        customer_name="Nadia Ali",
        customer_contact="nadia@example.com",
        channel="Email",
        subject="Damaged delivery",
        message="The item arrived broken in the box.",
        attachments=["photo.jpg", {"name": "receipt.pdf", "content_type": "application/pdf", "size_bytes": 1024}],
        date="2026-12-05T10:30:00Z",
    )
    assert item.action == "submit"
    assert item.channel == "email"
    assert item.subject == "Damaged delivery"
    assert len(item.attachments) == 2
    assert item.attachments[0].name == "photo.jpg"
    assert item.attachments[1].size_bytes == 1024


@pytest.mark.parametrize("bad_message", ["", "   ", "\n\t  ", None])
def test_empty_or_missing_message_rejected(bad_message):
    with pytest.raises(ValidationError) as exc_info:
        Agent03Input(channel="web", subject="Help", message=bad_message)
    msg = format_validation_error(exc_info.value).lower()
    assert "message" in msg


def test_message_over_max_length_rejected():
    too_long = "a" * (MAX_MESSAGE_LENGTH + 1)
    with pytest.raises(ValidationError) as exc_info:
        Agent03Input(channel="web", subject="Long", message=too_long)
    msg = format_validation_error(exc_info.value)
    assert str(MAX_MESSAGE_LENGTH) in msg


def test_unknown_channel_rejected():
    with pytest.raises(ValidationError) as exc_info:
        Agent03Input(channel="carrier_pigeon", subject="Test", message="Complaint text")
    msg = format_validation_error(exc_info.value).lower()
    assert "channel" in msg


@pytest.mark.parametrize("bad_date", ["05/12/2026", "not-a-date", "2026-13-45"])
def test_non_iso_date_rejected(bad_date):
    with pytest.raises(ValidationError) as exc_info:
        Agent03Input(channel="web", subject="Test", message="Complaint text", date=bad_date)
    msg = format_validation_error(exc_info.value).lower()
    assert "iso-8601" in msg


@pytest.mark.parametrize("raw_key", ["content", "bytes", "data"])
def test_attachment_with_raw_content_rejected(raw_key):
    with pytest.raises(ValidationError) as exc_info:
        Agent03Input(
            channel="web",
            subject="File",
            message="See attachment",
            attachments=[{"name": "doc.pdf", raw_key: "binary-payload"}],
        )
    msg = format_validation_error(exc_info.value).lower()
    assert "metadata only" in msg


def test_transition_without_complaint_id_rejected():
    with pytest.raises(ValidationError) as exc_info:
        Agent03Input(action="transition_status", target_status="assigned")
    msg = format_validation_error(exc_info.value).lower()
    assert "complaint_id" in msg


def test_invalid_target_status_rejected():
    with pytest.raises(ValidationError) as exc_info:
        Agent03Input(
            action="transition_status",
            complaint_id="cmp_1234",
            target_status="deleted_forever",
        )
    msg = format_validation_error(exc_info.value).lower()
    assert "target_status" in msg


@pytest.mark.parametrize("approver", ["agent_03", "Agent_03", "system", "SYSTEM", "ai", "bot"])
def test_self_approval_rejected(approver):
    with pytest.raises(ValidationError) as exc_info:
        Agent03Input(
            action="record_approval",
            complaint_id="cmp_1234",
            approved_by=approver,
            decision="approved",
            note="Attempting auto-approval",
        )
    msg = format_validation_error(exc_info.value).lower()
    assert "self-approval" in msg


def test_valid_approval_accepted():
    item = Agent03Input(
        action="record_approval",
        complaint_id="cmp_1234",
        approved_by="sara.manager",
        decision="approved",
        note="Verified with operations lead.",
    )
    assert item.action == "record_approval"
    assert item.decision == "approved"
    assert item.approved_by == "sara.manager"


def test_rejected_approval_accepted():
    item = Agent03Input(
        action="record_approval",
        complaint_id="cmp_1234",
        approved_by="sara.manager",
        decision="rejected",
        note="Insufficient evidence; keep in standard queue.",
    )
    assert item.action == "record_approval"
    assert item.decision == "rejected"


def test_unknown_fields_rejected():
    with pytest.raises(ValidationError) as exc_info:
        Agent03Input(
            channel="web",
            subject="Test",
            message="My order is late.",
            unexpected_extra="should_fail",
        )
    msg = format_validation_error(exc_info.value).lower()
    assert "unexpected_extra" in msg
