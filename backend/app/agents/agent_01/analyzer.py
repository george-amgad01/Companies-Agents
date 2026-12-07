"""Deterministic email analysis (summary, deadlines, action, priority).

This is the engine the agent uses when Kilo Gateway is not configured or
fails. It never invents facts: every sentence it returns is taken from the
email itself, and the result is labelled ``engine="heuristic"`` so the
dashboard and the API never present it as model output.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

from app.agents.agent_01 import deadlines as deadline_module
from app.agents.agent_01 import priority as priority_module
from app.agents.agent_01 import text as text_utils
from app.agents.agent_01.schemas import EmailAnalysis, EmailInput

TOPIC_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("Incident or outage", ("outage", "downtime", "incident", "breach", "crash", "failure", "not working", "انقطاع", "عطل")),
    ("Billing or invoice", ("invoice", "payment", "receipt", "refund", "billing", "فاتورة", "دفعة")),
    ("Report or status update", ("report", "status update", "progress", "metrics", "تقرير")),
    ("Approval request", ("approval", "approve", "sign off", "signature", "موافقة")),
    ("Meeting or scheduling", ("meeting", "invite", "invitation", "calendar", "zoom", "agenda", "rsvp", "اجتماع", "دعوة")),
    ("Marketing or newsletter", ("unsubscribe", "newsletter", "promotion", "discount", "offer", "sale", "coupon")),
    ("Company announcement", ("announcement", "announce", "office will be closed", "please note", "إعلان")),
    ("Deadline-sensitive request", ("deadline", "due", "submit", "submission", "بحلول", "تسليم")),
]

ACTION_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bplease\s+(?:[\w-]+\s+){0,4}(?:send|submit|review|approve|confirm|sign|update|share|prepare|complete|provide|reply|respond|upload|fill|join|attend|process|pay|call)\b",
        r"\b(?:we|i)\s+(?:need|require)\s+you\s+to\b",
        r"\b(?:can|could|would)\s+you\s+(?:please\s+)?[\w-]+",
        r"\baction required\b",
        r"\bkindly\s+\w+",
        r"^(?:please\s+)?(?:send|submit|review|approve|confirm|sign|update|share|prepare|complete|provide|reply|respond|upload|flag|include|join|attend|process|pay|call)\b",
        r"برجاء|من فضلك|مطلوب منك|أرسل|ارسل|سلم|راجع|أكد|وافق",
    )
)
RSVP_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\brsvp\b",
        r"\bconfirm (?:your )?attendance\b",
        r"\blet me know if you can (?:attend|make it)\b",
        r"\baccept the invite\b",
        r"تأكيد الحضور",
    )
)
INFORMATIONAL_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bno action (?:is )?required\b",
        r"\bfor your information\b",
        r"\bfyi\b",
        r"\bplease note\b",
        r"للعلم",
    )
)
PROMO_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (r"\bunsubscribe\b", r"\bnewsletter\b", r"\bpromotion\b", r"\b%d? ?off\b")
)


def _first_match(sentences: list[str], patterns) -> Optional[str]:
    for sentence in sentences:
        for pattern in patterns:
            if pattern.search(sentence):
                return sentence
    return None


def detect_topic(subject: str, body: str) -> str:
    haystack = f"{subject} {body}".lower()
    best_topic = "General correspondence"
    best_score = 0
    for topic, keywords in TOPIC_RULES:
        score = sum(1 for keyword in keywords if keyword in haystack)
        if score > best_score:
            best_topic, best_score = topic, score
    return best_topic


def find_required_action(sentences: list[str]) -> tuple[Optional[str], str]:
    """Return ``(sentence, kind)`` where kind is deliverable/rsvp/informational."""
    if _first_match(sentences, INFORMATIONAL_PATTERNS):
        return None, "informational"
    rsvp = _first_match(sentences, RSVP_PATTERNS)
    action = _first_match(sentences, ACTION_PATTERNS)
    if rsvp and (action is None or rsvp == action or "rsvp" in rsvp.lower()):
        return text_utils.normalize_whitespace(rsvp)[:400], "rsvp"
    if action:
        kind = "rsvp" if any(p.search(action) for p in RSVP_PATTERNS) else "deliverable"
        return text_utils.normalize_whitespace(action)[:400], kind
    if rsvp:
        return text_utils.normalize_whitespace(rsvp)[:400], "rsvp"
    return None, "informational"


def _reply_required(
    sentences: list[str], action_kind: str, required_action: Optional[str]
) -> bool:
    if _first_match(sentences, INFORMATIONAL_PATTERNS) or _first_match(
        sentences, PROMO_PATTERNS
    ):
        return False
    if action_kind in {"rsvp", "deliverable"} and required_action:
        return True
    return any(sentence.rstrip().endswith("?") for sentence in sentences)


def analyze_email(
    email: EmailInput,
    reference: Optional[datetime] = None,
    *,
    engine: str = "heuristic",
    llm_status: str = "not_configured",
) -> EmailAnalysis:
    """Analyse one email without a model, using only its own words."""
    reference = reference or email.received_at or datetime.now(timezone.utc)
    if reference.tzinfo is None:
        reference = reference.replace(tzinfo=timezone.utc)

    cleaned_body = text_utils.clean_body(email.body or "")
    content_missing = not (email.body or "").strip()
    language = text_utils.detect_language(f"{email.subject} {email.body}")

    sentences = text_utils.split_sentences(cleaned_body)
    if not sentences:
        sentences = text_utils.split_sentences(email.subject or "")

    summary = text_utils.extractive_summary(sentences)
    if not summary:
        summary = text_utils.normalize_whitespace(email.subject or "")

    key_points = text_utils.key_points_from(sentences, exclude=summary)
    if not key_points and sentences and not content_missing:
        # Short emails can be fully covered by the summary; the main points
        # then restate its sentences instead of being silently empty.
        key_points = [text_utils.truncate(sentence, 220) for sentence in sentences[:3]]
    deadlines = deadline_module.extract_deadlines(email.subject, cleaned_body, reference)
    if priority_module.is_promotional(f"{email.subject}\n{cleaned_body}"):
        # "today only" and "until Friday" in a newsletter are marketing
        # urgency, not deadlines; only explicit calendar dates survive.
        deadlines = [d for d in deadlines if d.kind == "explicit_date"]
    required_action, action_kind = find_required_action(sentences)
    reply_required = _reply_required(sentences, action_kind, required_action)
    topic = detect_topic(email.subject, cleaned_body)

    assessment = priority_module.score_priority(
        subject=email.subject,
        body=cleaned_body,
        sender=email.sender,
        sender_name=email.sender_name,
        deadlines=deadlines,
        required_action=required_action,
        action_kind=action_kind,
        reply_required=reply_required,
        content_missing=content_missing,
        language=language,
    )

    return EmailAnalysis(
        summary=summary,
        main_topic=topic,
        key_points=key_points,
        deadlines=deadlines,
        required_action=required_action,
        action_kind=action_kind,  # type: ignore[arg-type]
        reply_required=reply_required,
        priority=assessment,
        language=language,
        engine="heuristic" if engine == "heuristic" else "kilo_gateway",
        llm_status=llm_status,
        content_missing=content_missing,
    )
