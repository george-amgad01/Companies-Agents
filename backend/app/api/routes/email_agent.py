"""Email Agent API (agent_01).

Mounted under ``/api/agents/email`` so the endpoints line up with the agent's
frontend route (``/agents/email``) while staying inside the existing Flask
blueprint architecture. Every response uses the platform's
``{"success": bool, ...}`` envelope, and failures return a stable error code.
"""

from __future__ import annotations

from typing import Any, Optional

from flask import Blueprint, jsonify, request
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.agents.agent_01.schemas import EmailInput, PRIORITY_LEVELS
from app.agents.agent_01.service import EmailAgentService, EmailNotFoundError
from app.api.schemas.email import (
    AnalyzeRequest,
    BatchProcessRequest,
    EmailImportRequest,
    EmailProcessRequest,
    SamplesRequest,
)
from app.core.logging import get_logger
from app.repositories.email_repository import DatabaseUnavailableError

logger = get_logger(__name__)

email_agent_bp = Blueprint("email_agent", __name__, url_prefix="/api/agents/email")


def _service() -> EmailAgentService:
    from app.agents.agent_01.service import get_email_service

    return get_email_service()


def _fail(code: str, message: str, status: int, details: Optional[dict[str, Any]] = None):
    payload: dict[str, Any] = {"success": False, "error": code, "message": message}
    if details:
        payload["details"] = details
    return jsonify(payload), status


def _handle(exc: Exception, context: str):
    if isinstance(exc, EmailNotFoundError):
        return _fail("email_not_found", f"Email not found: {exc}", 404)
    if isinstance(exc, ValidationError):
        first = exc.errors()[0]
        location = ".".join(str(part) for part in first.get("loc", ()))
        return _fail(
            "validation_error",
            f"{location}: {first.get('msg', 'invalid value')}".strip(": "),
            400,
            {"errors": exc.errors()[:5]},
        )
    if isinstance(exc, ValueError):
        return _fail("validation_error", str(exc), 400)
    if isinstance(exc, DatabaseUnavailableError):
        return _fail("database_unavailable", str(exc), 503)
    if isinstance(exc, SQLAlchemyError):
        return _fail("database_error", f"{exc.__class__.__name__}: {exc}", 503)
    logger.exception("Email Agent request failed: %s", context)
    return _fail("internal_error", f"{exc.__class__.__name__}: {exc}", 500)


def _limit(default: int = 50) -> int:
    raw = request.args.get("limit", default)
    try:
        return max(1, min(int(raw), 200))
    except (TypeError, ValueError):
        return default


@email_agent_bp.get("/status")
def email_agent_status():
    """Agent, database and LLM readiness."""
    try:
        return jsonify({"success": True, "agent": _service().status()}), 200
    except Exception as exc:  # pragma: no cover - defensive
        return _handle(exc, "status")


@email_agent_bp.get("/stats")
def email_agent_stats():
    """Totals and per-priority counts for the dashboard."""
    try:
        return jsonify({"success": True, "stats": _service().stats()}), 200
    except Exception as exc:
        return _handle(exc, "stats")


@email_agent_bp.get("/emails")
def list_emails():
    """List stored emails, optionally filtered by priority, status or text."""
    try:
        service = _service()
        emails = service.list_emails(
            priority=request.args.get("priority"),
            processing_status=request.args.get("status"),
            search=request.args.get("q"),
            limit=_limit(),
            ranked=request.args.get("ranked", "").lower() in {"1", "true", "yes"},
        )
        return (
            jsonify(
                {
                    "success": True,
                    "emails": emails,
                    "count": len(emails),
                    "priorities": list(PRIORITY_LEVELS),
                }
            ),
            200,
        )
    except Exception as exc:
        return _handle(exc, "list_emails")


@email_agent_bp.post("/emails")
def import_emails():
    """Import one email, a list of emails, or ``{"emails": [...]}``."""
    raw = request.get_json(silent=True)
    if raw is None:
        return _fail("invalid_json", "Request body must be JSON", 400)

    try:
        if isinstance(raw, list):
            payloads = raw
            process = False
        else:
            parsed = EmailImportRequest(**raw) if "emails" in raw or "email" in raw else None
            if parsed is not None:
                payloads = parsed.emails or ([parsed.email] if parsed.email else [])
                process = parsed.process
            else:
                payloads = [raw]
                process = bool(raw.get("process"))
    except ValidationError as exc:
        return _handle(exc, "import_emails")

    if not payloads:
        return _fail("validation_error", "Provide at least one email to import", 400)

    try:
        service = _service()
        result = service.import_emails(payloads)
        if process:
            processed: list[str] = []
            for email_id in result["imported"]:
                service.process_email(email_id)
                processed.append(email_id)
            result["processed"] = processed
    except Exception as exc:
        return _handle(exc, "import_emails")

    if result["imported_count"] == 0 and result["duplicate_count"] == 0:
        return _fail(
            "validation_error",
            "No email could be imported",
            400,
            {"rejected": result["rejected"]},
        )
    status = 201 if result["imported_count"] else 200
    return jsonify({"success": True, **result}), status


@email_agent_bp.get("/ranked")
def ranked_emails():
    """Emails ordered by priority, then nearest deadline, then recency."""
    try:
        emails = _service().ranked_emails(
            priority=request.args.get("priority"), limit=_limit()
        )
        return jsonify({"success": True, "emails": emails, "count": len(emails)}), 200
    except Exception as exc:
        return _handle(exc, "ranked_emails")


@email_agent_bp.get("/emails/<email_id>")
def get_email(email_id: str):
    """Full processing details for one email."""
    try:
        return jsonify({"success": True, "email": _service().get_email(email_id)}), 200
    except Exception as exc:
        return _handle(exc, "get_email")


@email_agent_bp.get("/emails/<email_id>/summary")
def get_email_summary(email_id: str):
    try:
        email = _service().get_email(email_id)
    except Exception as exc:
        return _handle(exc, "get_email_summary")
    return (
        jsonify(
            {
                "success": True,
                "email_id": email["email_id"],
                "summary": {
                    "subject": email["subject"],
                    "sender": email["sender"],
                    "sender_name": email["sender_name"],
                    "short_summary": email["summary"],
                    "main_topic": email["main_topic"],
                    "key_points": email["key_points"],
                    "deadlines": email["deadlines"],
                    "required_action": email["required_action"],
                    "reply_required": email["reply_required"],
                    "language": email["language"],
                    "engine": email["engine"],
                },
            }
        ),
        200,
    )


@email_agent_bp.get("/emails/<email_id>/priority")
def get_email_priority(email_id: str):
    try:
        email = _service().get_email(email_id)
    except Exception as exc:
        return _handle(exc, "get_email_priority")
    return (
        jsonify(
            {
                "success": True,
                "email_id": email["email_id"],
                "priority": {
                    "level": email["priority"],
                    "score": email["priority_score"],
                    "confidence": email["confidence"],
                    "explanation": email["priority_explanation"],
                    "signals": email["priority_signals"],
                    "next_deadline_at": email["next_deadline_at"],
                    "next_deadline_days": email["next_deadline_days"],
                },
            }
        ),
        200,
    )


@email_agent_bp.post("/emails/<email_id>/process")
def process_email(email_id: str):
    """Process (or reprocess, with ``{"force": true}``) one email."""
    raw = request.get_json(silent=True) or {}
    try:
        options = EmailProcessRequest(**raw)
    except ValidationError as exc:
        return _handle(exc, "process_email")
    try:
        result = _service().process_email(email_id, force=options.force)
        return jsonify({"success": True, **result}), 200
    except Exception as exc:
        return _handle(exc, "process_email")


@email_agent_bp.post("/process")
def process_batch():
    """Process specific emails, or every pending one."""
    raw = request.get_json(silent=True) or {}
    try:
        options = BatchProcessRequest(**raw)
    except ValidationError as exc:
        return _handle(exc, "process_batch")
    try:
        service = _service()
        if options.email_ids:
            results = []
            errors = []
            for email_id in options.email_ids:
                try:
                    results.append(service.process_email(email_id)["email"]["email_id"])
                except Exception as exc:
                    errors.append({"email_id": email_id, "error": str(exc)})
            return (
                jsonify(
                    {
                        "success": True,
                        "processed": results,
                        "processed_count": len(results),
                        "failed": errors,
                        "failed_count": len(errors),
                    }
                ),
                200,
            )
        return jsonify({"success": True, **service.process_pending(limit=options.limit)}), 200
    except Exception as exc:
        return _handle(exc, "process_batch")


@email_agent_bp.post("/analyze")
def analyze_email():
    """Summarise and classify an email without storing it."""
    raw = request.get_json(silent=True) or {}
    try:
        options = AnalyzeRequest(**raw)
        email = EmailInput(**options.email)
    except ValidationError as exc:
        return _handle(exc, "analyze_email")
    try:
        analysis = _service().analyze(email)
        return jsonify({"success": True, "analysis": analysis.model_dump(mode="json")}), 200
    except Exception as exc:
        return _handle(exc, "analyze_email")


@email_agent_bp.post("/samples")
def load_samples():
    """Import the realistic sample emails (optionally processing them)."""
    raw = request.get_json(silent=True) or {}
    try:
        options = SamplesRequest(**raw)
    except ValidationError as exc:
        return _handle(exc, "load_samples")
    try:
        return jsonify({"success": True, **_service().load_samples(process=options.process)}), 200
    except Exception as exc:
        return _handle(exc, "load_samples")
