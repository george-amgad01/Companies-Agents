"""Email Agent service layer.

Owns the workflow the agent exposes: import, analyse, persist, rank, report.
The Flask API, the orchestrator action and the CLI all call this service, so
behaviour stays identical whichever entry point is used.
"""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from typing import Any, Optional, Sequence

from pydantic import ValidationError

from app.agents.agent_01 import analyzer, llm, samples
from app.agents.agent_01.schemas import EmailAnalysis, EmailInput, PRIORITY_LEVELS
from app.repositories.email_repository import (
    EmailRepository,
    get_email_repository,
    serialize,
)

logger = logging.getLogger(__name__)

SUPPORTED_ACTIONS = (
    "status",
    "stats",
    "list_ranked",
    "get_email",
    "import_emails",
    "process_email",
    "reprocess_email",
    "process_pending",
    "analyze_email",
    "load_samples",
)


class EmailNotFoundError(LookupError):
    """Raised when an email id is not stored."""


class EmailAgentService:
    """Coordinates analysis and persistence for the Email Agent."""

    def __init__(
        self,
        repository: Optional[EmailRepository] = None,
        llm_client: Any = None,
        allow_llm: bool = True,
    ) -> None:
        self.repository = repository or get_email_repository()
        self._llm_client = llm_client
        self._allow_llm = allow_llm

    # -- helpers -------------------------------------------------------------
    @property
    def llm_client(self) -> Any:
        if self._llm_client is not None:
            return self._llm_client
        from app.integrations.kilo_gateway import get_kilo_client

        return get_kilo_client()

    @staticmethod
    def build_email_key(email: EmailInput) -> str:
        """Stable identifier: provider message id, else a content fingerprint."""
        if email.message_id and email.message_id.strip():
            return f"msg:{email.message_id.strip()}"
        received = email.received_at.isoformat() if email.received_at else ""
        fingerprint = "|".join(
            [
                (email.sender or "").strip().lower(),
                (email.subject or "").strip().lower(),
                (email.body or "").strip()[:4000],
                received,
            ]
        )
        return "fp:" + hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()[:40]

    @staticmethod
    def build_email_id(email_key: str) -> str:
        return "eml_" + hashlib.sha256(email_key.encode("utf-8")).hexdigest()[:16]

    def _coerce(self, payload: Any) -> EmailInput:
        if isinstance(payload, EmailInput):
            return payload
        return EmailInput(**payload)

    # -- analysis ------------------------------------------------------------
    def analyze(self, email: EmailInput) -> EmailAnalysis:
        """Analyse one email, preferring Kilo Gateway and labelling the engine."""
        reference = email.received_at or datetime.now(timezone.utc)
        if self._allow_llm:
            analysis, meta = llm.analyze_with_llm(
                email, reference, client=self.llm_client
            )
            if analysis is not None:
                return analysis
            status = str(meta.get("status") or "error")
            if status != "not_configured":
                logger.warning(
                    "Email Agent: Kilo Gateway unusable (%s); using deterministic analysis",
                    status,
                )
            return analyzer.analyze_email(
                email, reference, engine="heuristic", llm_status=status
            )
        return analyzer.analyze_email(
            email, reference, engine="heuristic", llm_status="disabled"
        )

    # -- imports -------------------------------------------------------------
    def import_emails(self, payloads: Sequence[Any]) -> dict[str, Any]:
        """Store emails, skipping duplicates by their stable key."""
        imported: list[str] = []
        duplicates: list[str] = []
        rejected: list[dict[str, Any]] = []

        for index, payload in enumerate(payloads):
            try:
                email = self._coerce(payload)
            except ValidationError as exc:
                rejected.append(
                    {
                        "index": index,
                        "error": "validation_error",
                        "message": exc.errors()[0].get("msg", "invalid email"),
                    }
                )
                continue

            email_key = self.build_email_key(email)
            email_id = self.build_email_id(email_key)
            row = {
                "email_id": email_id,
                "email_key": email_key,
                "message_id": email.message_id,
                "thread_id": email.thread_id,
                "sender": email.sender,
                "sender_name": email.sender_name,
                "recipient": email.recipient,
                "subject": email.subject or "",
                "body": email.body or "",
                "received_at": email.received_at or datetime.now(timezone.utc),
                "processing_status": "imported",
            }
            try:
                _, created = self.repository.add_email(row)
            except Exception as exc:  # database failure must be reported, not hidden
                rejected.append(
                    {
                        "index": index,
                        "error": "database_error",
                        "message": f"{exc.__class__.__name__}: {exc}",
                    }
                )
                continue
            if created:
                imported.append(email_id)
            else:
                duplicates.append(email_id)

        return {
            "imported": imported,
            "duplicates": duplicates,
            "rejected": rejected,
            "imported_count": len(imported),
            "duplicate_count": len(duplicates),
            "rejected_count": len(rejected),
        }

    # -- processing ----------------------------------------------------------
    def process_email(self, email_id: str, force: bool = False) -> dict[str, Any]:
        """Analyse and store one email. Idempotent unless ``force`` is set."""
        record = self.repository.get(email_id)
        if record is None:
            raise EmailNotFoundError(email_id)

        if record.processing_status == "processed" and not force:
            return {
                "email": serialize(record),
                "reprocessed": False,
                "engine": record.engine,
                "llm_status": record.llm_status,
            }

        email = EmailInput(
            message_id=record.message_id,
            thread_id=record.thread_id,
            sender=record.sender,
            sender_name=record.sender_name,
            recipient=record.recipient,
            subject=record.subject or "",
            body=record.body or "",
            received_at=record.received_at,
        )
        try:
            analysis = self.analyze(email)
        except Exception as exc:
            self.repository.mark_failed(email_id, f"{exc.__class__.__name__}: {exc}")
            raise

        fields = analysis.to_record_fields()
        fields["processing_attempts"] = (record.processing_attempts or 0) + 1
        fields["processed_at"] = datetime.now(timezone.utc)
        saved = self.repository.save_analysis(email_id, fields)
        self.repository.recompute_ranks()
        saved = self.repository.get(email_id)

        return {
            "email": serialize(saved or record),
            "reprocessed": record.processing_status == "processed",
            "engine": analysis.engine,
            "llm_status": analysis.llm_status,
        }

    def process_pending(self, limit: int = 50) -> dict[str, Any]:
        """Process every imported or previously failed email."""
        pending = self.repository.pending(limit=limit)
        processed: list[str] = []
        failed: list[dict[str, str]] = []
        for record in pending:
            try:
                self.process_email(record.email_id, force=False)
                processed.append(record.email_id)
            except Exception as exc:
                failed.append({"email_id": record.email_id, "error": str(exc)})
        return {
            "processed": processed,
            "processed_count": len(processed),
            "failed": failed,
            "failed_count": len(failed),
        }

    # -- reads ---------------------------------------------------------------
    def get_email(self, email_id: str) -> dict[str, Any]:
        record = self.repository.get(email_id)
        if record is None:
            raise EmailNotFoundError(email_id)
        return serialize(record)

    def list_emails(
        self,
        *,
        priority: Optional[str] = None,
        processing_status: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        ranked: bool = False,
    ) -> list[dict[str, Any]]:
        if priority and priority.upper() not in PRIORITY_LEVELS:
            raise ValueError(f"Unknown priority: {priority}")
        records = self.repository.list_emails(
            priority=priority,
            processing_status=processing_status,
            search=search,
            limit=limit,
            ranked=ranked,
        )
        return [serialize(record) for record in records]

    def ranked_emails(
        self, priority: Optional[str] = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        if priority and priority.upper() not in PRIORITY_LEVELS:
            raise ValueError(f"Unknown priority: {priority}")
        self.repository.recompute_ranks()
        records = self.repository.list_emails(
            priority=priority, limit=limit, ranked=True
        )
        return [serialize(record) for record in records if record.processing_status == "processed"]

    def stats(self) -> dict[str, Any]:
        totals = self.repository.totals()
        counts = self.repository.priority_counts()
        return {
            "total_emails": totals["total"],
            "processed": totals["processed"],
            "pending": totals["pending"],
            "failed": totals["failed"],
            "by_priority": counts,
            "critical": counts["CRITICAL"],
            "high": counts["HIGH"],
            "medium": counts["MEDIUM"],
            "low": counts["LOW"],
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def status(self) -> dict[str, Any]:
        database = self.repository.status()
        try:
            configured = bool(self.llm_client.is_configured())
            model = getattr(self.llm_client, "model", None)
        except Exception:  # pragma: no cover - defensive
            configured, model = False, None
        return {
            "agent_id": "agent_01",
            "name": "Email Agent",
            "implementation_status": "ready",
            "database": database,
            "llm": {
                "provider": "kilo_gateway",
                "configured": configured,
                "model": model,
                "fallback_engine": "deterministic-heuristic",
            },
            "actions": list(SUPPORTED_ACTIONS),
            "priorities": list(PRIORITY_LEVELS),
        }

    # -- samples -------------------------------------------------------------
    def load_samples(self, process: bool = True) -> dict[str, Any]:
        payloads = samples.build_sample_emails()
        result = self.import_emails(payloads)
        processed: list[str] = []
        if process:
            for email_id in result["imported"]:
                try:
                    self.process_email(email_id)
                    processed.append(email_id)
                except Exception as exc:  # pragma: no cover - defensive
                    logger.warning("Sample %s failed to process: %s", email_id, exc)
            for email_id in result["duplicates"]:
                record = self.repository.get(email_id)
                if record is not None and record.processing_status != "processed":
                    try:
                        self.process_email(email_id)
                        processed.append(email_id)
                    except Exception as exc:  # pragma: no cover - defensive
                        logger.warning("Sample %s failed to process: %s", email_id, exc)
        result["processed"] = processed
        result["processed_count"] = len(processed)
        result["stats"] = self.stats()
        return result


_service: Optional[EmailAgentService] = None


def get_email_service() -> EmailAgentService:
    global _service
    if _service is None:
        _service = EmailAgentService()
    return _service


def reset_email_service() -> None:
    """Drop the cached service (tests switch database and LLM clients)."""
    global _service
    _service = None
