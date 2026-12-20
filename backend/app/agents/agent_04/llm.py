"""Optional LLM summary for Agent 04 (advisory text only, never affects scoring)."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Sequence

from app.agents.agent_04.prompts import build_messages
from app.core.logging import get_logger
from app.integrations.kilo_gateway import get_kilo_client

logger = get_logger(__name__)

MAX_INPUT_CHARS = 6000
MAX_SUMMARY_CHARS = 700
MAX_STRENGTH_CHARS = 200
MAX_STRENGTHS = 3

_EMAIL_RE = re.compile(r"[\w.+-]{1,64}@[\w-]+(?:\.[\w-]+)+")
_URL_RE = re.compile(
    r"(?:https?://|www\.)\S+|"
    r"(?<![\w@.-])(?:[a-z0-9-]+\.)+"
    r"(?:com|org|net|io|dev|co|me|ai|app|edu|gov|info|biz|uk|eg|sa|ae|de|fr|ca|au|in|gg|ly|be|tv|cc|xyz|tech|site|online|page|link)"
    r"(?:\.[a-z]{2})?/\S*",
    re.IGNORECASE,
)
_PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d\s\-().]{6,}\d")
_LONG_DIGITS_RE = re.compile(r"\d{7,}")
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

_FAILURE_STATUSES = {"not_configured", "unavailable", "rate_limited", "timeout", "error"}


def redact_cv(text: str, names: Sequence[str] = ()) -> str:
    """Truncate first (bounds regex cost), remove contact details and names."""
    cleaned = (text or "")[:MAX_INPUT_CHARS]
    cleaned = _EMAIL_RE.sub("[email]", cleaned)
    cleaned = _URL_RE.sub("[link]", cleaned)
    cleaned = _PHONE_RE.sub("[number]", cleaned)
    cleaned = _LONG_DIGITS_RE.sub("[number]", cleaned)
    for name in names:
        if name and len(name.strip()) >= 3:
            cleaned = re.sub(re.escape(name.strip()), "[name]", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def _result(
    status: str,
    used: bool,
    summary: Optional[str] = None,
    strengths: Optional[List[str]] = None,
) -> Dict[str, Any]:
    return {
        "kilo_gateway_used": used,
        "llm_status": status,
        "ai_summary": summary,
        "ai_strengths": strengths or [],
    }


def _parse(content: Optional[str]) -> Optional[Dict[str, Any]]:
    if not content:
        return None
    try:
        data = json.loads(_FENCE_RE.sub("", content.strip()))
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def generate_ai_summary(
    cv_text: str,
    language: str,
    job_title: str,
    matched_skills: Sequence[str],
    missing_skills: Sequence[str],
    candidate_names: Sequence[str] = (),
) -> Dict[str, Any]:
    """Return advisory AI fields. Never raises; never changes deterministic output."""
    try:
        client = get_kilo_client()
        if not client.is_configured():
            return _result("not_configured", used=False)
        messages = build_messages(
            redact_cv(cv_text, candidate_names),
            language,
            job_title,
            matched_skills,
            missing_skills,
        )
        response = client.chat(
            messages=messages,
            temperature=0.2,
            max_tokens=500,
            response_format={"type": "json_object"},
        )
    except Exception:  # never log content
        logger.warning("agent_04 AI summary failed before completion")
        return _result("error", used=True)

    status = (response or {}).get("status")
    if status != "success":
        return _result(status if status in _FAILURE_STATUSES else "error", used=True)

    data = _parse(response.get("content"))
    summary = data.get("summary") if data else None
    if not isinstance(summary, str) or not summary.strip():
        return _result("invalid_output", used=True)

    raw = data.get("strengths")
    strengths = [
        s.strip()[:MAX_STRENGTH_CHARS]
        for s in (raw if isinstance(raw, list) else [])
        if isinstance(s, str) and s.strip()
    ][:MAX_STRENGTHS]
    return _result(
        "used",
        used=True,
        summary=summary.strip()[:MAX_SUMMARY_CHARS],
        strengths=strengths,
    ) 
    