"""Kilo Gateway analysis with strict JSON validation.

The gateway is the only LLM path (no provider SDKs). When it is not
configured, fails, or returns something that does not validate, the caller
falls back to the deterministic analyzer: nothing is invented and the
resulting record is labelled with the engine that actually produced it.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import ValidationError

from app.agents.agent_01 import analyzer, prompts
from app.agents.agent_01.schemas import (
    DeadlineInfo,
    EmailAnalysis,
    EmailInput,
    LLMEmailAnalysis,
    PriorityAssessment,
    PrioritySignal,
)
from app.core.logging import get_logger
from app.integrations.kilo_gateway import get_kilo_client

logger = get_logger(__name__)

MAX_ATTEMPTS = 2
REPAIR_INSTRUCTION = (
    "Your previous reply could not be used. Return ONLY the JSON object "
    "described in the system prompt: no prose, no code fences, no comments."
)


def _extract_json(raw: Optional[str]) -> Optional[dict[str, Any]]:
    """Pull the first JSON object out of a model reply."""
    if not raw:
        return None
    text = raw.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _merge(
    email: EmailInput, parsed: LLMEmailAnalysis, reference: datetime
) -> EmailAnalysis:
    """Combine the model's reading with deterministic evidence for ordering."""
    deterministic = analyzer.analyze_email(email, reference)

    deadlines = list(deterministic.deadlines)
    known = {d.text.lower() for d in deadlines}
    for item in parsed.deadlines:
        if item.text and item.text.lower() not in known:
            deadlines.append(
                DeadlineInfo(text=item.text, kind="model_reference")
            )

    reason = (parsed.priority_reason or "").strip()
    explanation = (
        f"{parsed.priority_level} (score {deterministic.priority.score:.0f}/100). "
        + (reason if reason else deterministic.priority.explanation)
    )
    signals = list(deterministic.priority.signals)
    if reason:
        signals.append(
            PrioritySignal(signal="model_reason", weight=0.0, evidence=reason[:240])
        )

    return EmailAnalysis(
        summary=parsed.summary.strip(),
        main_topic=parsed.main_topic or deterministic.main_topic,
        key_points=[point.strip() for point in parsed.key_points if point.strip()],
        deadlines=deadlines,
        required_action=(parsed.required_action or None),
        action_kind=deterministic.action_kind,
        reply_required=parsed.reply_required,
        priority=PriorityAssessment(
            level=parsed.priority_level,
            score=deterministic.priority.score,
            confidence=(
                round(min(max(parsed.confidence, 0.05), 1.0), 2)
                if parsed.confidence is not None
                else deterministic.priority.confidence
            ),
            explanation=explanation,
            signals=signals,
        ),
        language=parsed.language or deterministic.language,
        engine="kilo_gateway",
        llm_status="success",
        content_missing=deterministic.content_missing,
    )


def analyze_with_llm(
    email: EmailInput,
    reference: Optional[datetime] = None,
    client: Any = None,
) -> tuple[Optional[EmailAnalysis], dict[str, Any]]:
    """Ask Kilo Gateway for an analysis.

    Returns ``(analysis, meta)``. ``analysis`` is None whenever the model was
    unavailable or its output was unusable; ``meta['status']`` explains why.
    """
    reference = reference or email.received_at or datetime.now(timezone.utc)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)

    gateway = client or get_kilo_client()
    meta: dict[str, Any] = {
        "status": "not_configured",
        "provider": "kilo_gateway",
        "message": "",
        "latency_ms": None,
        "attempts": 0,
    }

    if not gateway.is_configured():
        meta["message"] = "Kilo Gateway credentials are not configured."
        return None, meta

    messages = prompts.build_messages(email, reference)
    last_error = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        meta["attempts"] = attempt
        response = gateway.chat(messages, temperature=0.1, max_tokens=900)
        status = response.get("status")
        if status != "success":
            meta["status"] = status or "error"
            meta["message"] = response.get("message") or "Kilo Gateway request failed"
            logger.warning("Kilo Gateway analysis failed: %s", meta["message"])
            return None, meta

        payload = _extract_json(response.get("content"))
        if payload is None:
            last_error = "model reply was not valid JSON"
            messages = messages + [
                {"role": "assistant", "content": (response.get("content") or "")[:2000]},
                {"role": "user", "content": REPAIR_INSTRUCTION},
            ]
            continue

        try:
            parsed = LLMEmailAnalysis(**payload)
        except ValidationError as exc:
            last_error = f"model JSON failed validation: {exc.errors()[:2]}"
            messages = messages + [
                {"role": "assistant", "content": json.dumps(payload)[:2000]},
                {"role": "user", "content": REPAIR_INSTRUCTION},
            ]
            continue

        meta.update(
            {
                "status": "success",
                "message": "Kilo Gateway analysis",
                "latency_ms": response.get("latency_ms"),
                "model": response.get("model"),
            }
        )
        return _merge(email, parsed, reference), meta

    meta["status"] = "invalid_response"
    meta["message"] = last_error or "model reply could not be used"
    logger.warning("Kilo Gateway analysis unusable: %s", meta["message"])
    return None, meta
