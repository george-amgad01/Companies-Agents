from sqlalchemy.orm import selectinload

from app.models import SessionLocal
from app.models.meeting import (
    Meeting,
    MeetingDecision,
    MeetingActionItem,
)


def save_meeting(transcript: str, analysis: dict) -> int:
    """Save meeting analysis and return its ID."""

    db = SessionLocal()

    try:
        meeting = Meeting(
            transcript=transcript,
            summary=analysis["summary"],
        )

        for decision in analysis["decisions"]:
            meeting.decisions.append(
                MeetingDecision(
                    description=decision["description"],
                    evidence=decision.get("evidence"),
                )
            )

        for item in analysis["action_items"]:
            meeting.action_items.append(
                MeetingActionItem(
                    title=item["title"],
                    employee_name=item.get("employee_name"),
                    deadline=item.get("deadline"),
                    confidence=item["confidence"],
                    evidence=item.get("evidence"),
                )
            )

        db.add(meeting)
        db.commit()
        db.refresh(meeting)

        return meeting.id

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def get_meeting(meeting_id: int) -> dict | None:
    """Retrieve a meeting with its decisions and action items."""

    db = SessionLocal()

    try:
        meeting = (
            db.query(Meeting)
            .options(
                selectinload(Meeting.decisions),
                selectinload(Meeting.action_items),
            )
            .filter(Meeting.id == meeting_id)
            .first()
        )

        if meeting is None:
            return None

        return {
            "id": meeting.id,
            "transcript": meeting.transcript,
            "summary": meeting.summary,
            "created_at": meeting.created_at.isoformat(),
            "decisions": [
                {
                    "description": decision.description,
                    "evidence": decision.evidence,
                }
                for decision in meeting.decisions
            ],
            "action_items": [
                {
                    "id": item.id,
                    "meeting_id": item.meeting_id,
                    "title": item.title,
                    "employee_name": item.employee_name,
                    "deadline": item.deadline,
                    "confidence": item.confidence,
                    "evidence": item.evidence,
                }
                for item in meeting.action_items
            ],
        }

    finally:
        db.close()
