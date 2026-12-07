"""Deterministic priority scoring for the Email Agent.

Priority is decided from evidence, not from keywords alone: deadline
proximity, whether an action is requested, who the sender is, business
impact, time-pressure wording, and negative signals such as newsletters or
announcements. A bare "urgent" without any of the other evidence is recorded
and then deliberately discounted.
"""

from __future__ import annotations

from typing import Optional, Sequence

from app.agents.agent_01.schemas import (
    PRIORITY_ORDER,
    DeadlineInfo,
    PriorityAssessment,
    PriorityLevel,
    PrioritySignal,
)

CRITICAL_THRESHOLD = 75.0
HIGH_THRESHOLD = 52.0
MEDIUM_THRESHOLD = 28.0

EXECUTIVE_ROLES = (
    "ceo", "cto", "cfo", "coo", "founder", "president", "chairman", "director",
    "dean", "professor", "dr.", "doctor", "vice president", "vp ", "الدكتور",
    "المدير", "رئيس", "أ.د", "د.",
)
MANAGER_ROLES = (
    "manager", "head of", "team lead", "lead ", "hr ", "people ops", "finance",
    "legal", "compliance", "security", "operations", "supervisor",
    "مشرف", "رئيس القسم",
)
CLIENT_ROLES = (
    "client", "customer", "vendor", "supplier", "partner", "billing", "accounts",
    "sales", "recruiter", "support", "عميل", "مورد",
)
AUTOMATED_SENDERS = (
    "no-reply", "noreply", "do-not-reply", "newsletter", "notifications",
    "notification", "marketing", "promotions", "digest", "mailer", "updates@",
    "info@", "hello@",
)

IMPACT_KEYWORDS = (
    "contract", "invoice", "payment", "budget", "revenue", "penalty", "legal",
    "compliance", "security", "breach", "outage", "downtime", "production",
    "payroll", "tax", "audit", "refund", "fine", "deadline", "exam",
    "submission", "interview", "عقد", "فاتورة", "دفعة", "ميزانية", "امتحان",
    "تسليم", "مخالفة", "أمن",
)
PRESSURE_PHRASES = (
    "immediately", "as soon as possible", "asap", "cannot wait", "can't wait",
    "final notice", "overdue", "expires", "expiring", "last chance", "today",
    "right away", "critical", "فورا", "فوراً", "عاجل", "حالا", "حالاً", "نهائي",
    "اليوم",
)
URGENCY_ONLY_WORDS = (
    "urgent", "urgency", "important", "action required", "attention", "هام", "مهم",
)
PROMO_MARKERS = (
    "unsubscribe", "newsletter", "promotion", "promotional", "discount", "% off",
    "sale", "offer", "coupon", "deal", "webinar", "subscribe", "خصم", "عرض",
    "اشترك",
)
ANNOUNCEMENT_MARKERS = (
    "announcement", "announce", "fyi", "for your information", "no action required",
    "no action is required", "please note", "office will be closed", "إعلان", "للعلم",
)
MEETING_MARKERS = (
    "meeting", "invite", "invitation", "calendar", "zoom", "google meet", "teams",
    "rsvp", "agenda", "اجتماع", "دعوة",
)

SIGNAL_LABELS = {
    "deadline": "deadline",
    "action_requested": "explicit action requested",
    "reply_expected": "reply or confirmation expected",
    "sender_executive": "sender is a senior decision maker",
    "sender_manager": "sender owns the process or team",
    "sender_client": "sender is a client, vendor or partner",
    "sender_automated": "sender is an automated or marketing address",
    "business_impact": "business-impact terms present",
    "time_pressure": "time-pressure wording",
    "urgency_keyword_only": "urgency wording without supporting evidence",
    "promotional": "promotional or newsletter content",
    "announcement": "informational announcement",
    "meeting": "meeting or scheduling request",
    "meeting_cap": "meeting without immediate urgency is capped at MEDIUM",
    "promotional_cap": "promotional mail is LOW regardless of urgency wording",
}


def is_promotional(text: str) -> bool:
    """True for newsletters and marketing mail (an unsubscribe link or 2+ markers)."""
    lowered = (text or "").lower()
    return "unsubscribe" in lowered or sum(
        1 for marker in PROMO_MARKERS if marker in lowered
    ) >= 2


def priority_rank_value(level: Optional[str]) -> int:
    """Numeric weight used for ordering (CRITICAL highest)."""
    return PRIORITY_ORDER.get((level or "").upper(), 0)


def level_for_score(score: float) -> PriorityLevel:
    if score >= CRITICAL_THRESHOLD:
        return "CRITICAL"
    if score >= HIGH_THRESHOLD:
        return "HIGH"
    if score >= MEDIUM_THRESHOLD:
        return "MEDIUM"
    return "LOW"


def deadline_weight(days: Optional[float]) -> float:
    """Weight for the nearest deadline, in days from now."""
    if days is None:
        return 0.0
    if days < 0:
        return 32.0
    if days <= 1:
        return 34.0
    if days <= 3:
        return 26.0
    if days <= 7:
        return 18.0
    if days <= 14:
        return 12.0
    if days <= 30:
        return 6.0
    return 2.0


def _sender_signal(sender: str, sender_name: Optional[str]) -> Optional[PrioritySignal]:
    haystack = f"{sender_name or ''} {sender or ''}".lower()
    if any(token in haystack for token in AUTOMATED_SENDERS):
        return PrioritySignal(
            signal="sender_automated", weight=-14.0, evidence=(sender_name or sender)[:80]
        )
    for token in EXECUTIVE_ROLES:
        if token in haystack:
            return PrioritySignal(
                signal="sender_executive", weight=16.0, evidence=(sender_name or sender)[:80]
            )
    for token in MANAGER_ROLES:
        if token in haystack:
            return PrioritySignal(
                signal="sender_manager", weight=12.0, evidence=(sender_name or sender)[:80]
            )
    for token in CLIENT_ROLES:
        if token in haystack:
            return PrioritySignal(
                signal="sender_client", weight=8.0, evidence=(sender_name or sender)[:80]
            )
    return None


def score_priority(
    *,
    subject: str,
    body: str,
    sender: str,
    sender_name: Optional[str] = None,
    deadlines: Sequence[DeadlineInfo] = (),
    required_action: Optional[str] = None,
    action_kind: str = "informational",
    reply_required: bool = False,
    content_missing: bool = False,
    language: str = "en",
) -> PriorityAssessment:
    """Score one email and explain the result."""
    text = f"{subject or ''}\n{body or ''}".lower()
    signals: list[PrioritySignal] = []

    dated = [d for d in deadlines if d.days_remaining is not None]
    nearest = min(dated, key=lambda d: d.days_remaining or 0.0) if dated else None
    if nearest is not None:
        weight = deadline_weight(nearest.days_remaining)
        if weight:
            days = nearest.days_remaining or 0.0
            when = "already passed" if days < 0 else f"in {days:.1f} days"
            signals.append(
                PrioritySignal(
                    signal="deadline",
                    weight=weight,
                    evidence=f"'{nearest.text}' {when}",
                )
            )

    if required_action:
        weight = 8.0 if action_kind == "rsvp" else 14.0
        signals.append(
            PrioritySignal(
                signal="action_requested",
                weight=weight,
                evidence=required_action[:160],
            )
        )
    if reply_required:
        signals.append(
            PrioritySignal(
                signal="reply_expected",
                weight=4.0,
                evidence="the email asks for a reply or confirmation",
            )
        )

    sender_signal = _sender_signal(sender, sender_name)
    if sender_signal is not None:
        signals.append(sender_signal)

    impact_hits = [word for word in IMPACT_KEYWORDS if word in text]
    if len(impact_hits) >= 2:
        signals.append(
            PrioritySignal(
                signal="business_impact",
                weight=10.0,
                evidence=", ".join(impact_hits[:4]),
            )
        )
    elif impact_hits:
        signals.append(
            PrioritySignal(signal="business_impact", weight=6.0, evidence=impact_hits[0])
        )

    corroborated = bool(nearest or required_action or impact_hits)
    pressure_hits = [word for word in PRESSURE_PHRASES if word in text]
    urgency_hits = [word for word in URGENCY_ONLY_WORDS if word in text]
    keyword_only = False
    if pressure_hits:
        signals.append(
            PrioritySignal(
                signal="time_pressure",
                weight=6.0 if corroborated else 2.0,
                evidence=", ".join(pressure_hits[:3]),
            )
        )
        keyword_only = not corroborated
    elif urgency_hits:
        keyword_only = not corroborated
        signals.append(
            PrioritySignal(
                signal="urgency_keyword_only",
                weight=2.0 if corroborated else 1.0,
                evidence=", ".join(urgency_hits[:2]),
            )
        )

    promo_hits = [word for word in PROMO_MARKERS if word in text]
    announcement_hits = [word for word in ANNOUNCEMENT_MARKERS if word in text]
    if promo_hits:
        signals.append(
            PrioritySignal(
                signal="promotional",
                weight=-22.0,
                evidence=", ".join(promo_hits[:3]),
            )
        )
    elif announcement_hits:
        signals.append(
            PrioritySignal(
                signal="announcement",
                weight=-14.0,
                evidence=", ".join(announcement_hits[:3]),
            )
        )

    meeting_hits = [word for word in MEETING_MARKERS if word in text]
    if meeting_hits:
        signals.append(
            PrioritySignal(
                signal="meeting",
                weight=10.0,
                evidence=", ".join(meeting_hits[:3]),
            )
        )

    raw_score = sum(signal.weight for signal in signals)
    score = max(0.0, min(100.0, raw_score))

    # A newsletter or promotion is LOW by definition, whatever urgency wording
    # it carries. Requiring an unsubscribe link or two promo markers keeps a
    # legitimate invoice that happens to say "offer" out of this rule.
    promo_strong = is_promotional(text)
    if promo_strong:
        # Marketing urgency ("today only", "expires soon") is not a real
        # deadline, so those signals are dropped rather than trusted.
        signals = [
            signal
            for signal in signals
            if signal.signal not in {"deadline", "time_pressure"}
        ]
        keyword_only = bool(pressure_hits or urgency_hits) or keyword_only
        score = max(0.0, min(sum(signal.weight for signal in signals), 18.0))
        signals.append(
            PrioritySignal(
                signal="promotional_cap",
                weight=0.0,
                evidence="promotional content, no business action for the reader",
            )
        )

    # A meeting invitation without a same-day deadline and without business
    # impact stays MEDIUM: the rubric puts ordinary meetings there.
    meeting_only = bool(meeting_hits) and not impact_hits
    if (
        not promo_strong
        and meeting_only
        and (nearest is None or (nearest.days_remaining or 0) > 1)
        and score >= HIGH_THRESHOLD
    ):
        score = HIGH_THRESHOLD - 1.0
        signals.append(
            PrioritySignal(
                signal="meeting_cap",
                weight=0.0,
                evidence="no same-day deadline and no business impact",
            )
        )

    level = "LOW" if promo_strong else level_for_score(score)

    positives = [s for s in signals if s.weight > 0]
    confidence = 0.5 + 0.08 * max(0, len(positives) - 1)
    if keyword_only:
        confidence -= 0.12
    if content_missing:
        confidence -= 0.25
    if language in {"ar", "mixed"}:
        confidence -= 0.08
    confidence = round(min(max(confidence, 0.2), 0.95), 2)

    explanation = _explain(level, score, signals, keyword_only)
    return PriorityAssessment(
        level=level,
        score=round(score, 1),
        confidence=confidence,
        explanation=explanation,
        signals=signals,
    )


def _explain(
    level: str, score: float, signals: Sequence[PrioritySignal], keyword_only: bool
) -> str:
    if not signals:
        return (
            f"{level} (score {score:.0f}/100). No deadline, action request, "
            "sender importance or business-impact signal was found."
        )
    ordered = sorted(signals, key=lambda s: abs(s.weight), reverse=True)
    parts = [
        f"{SIGNAL_LABELS.get(s.signal, s.signal)}: {s.evidence} ({s.weight:+.0f})"
        for s in ordered
    ]
    explanation = f"{level} (score {score:.0f}/100). " + "; ".join(parts) + "."
    if keyword_only:
        explanation += (
            " Urgency wording has no deadline, requested action or business impact "
            "behind it, so it is not treated as sufficient evidence on its own."
        )
    return explanation
