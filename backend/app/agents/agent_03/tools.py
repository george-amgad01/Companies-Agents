"""Agent 03 (Customer Complaints) deterministic tools and customizable rules.

All classification, priority, department routing, abusive-language detection,
prompt-injection neutralization, duplicate-hint checking, status lifecycle, and
human-approval recording are 100% deterministic and driven by ``ComplaintsConfig``
(no LLM / Kilo Gateway calls in Phase 1).

Privacy & Safety:
  - Never logs complaint text, customer names, or customer contacts.
  - Error messages never echo raw complaint text.
  - Complaint text is treated strictly as untrusted data.
  - Escalation is only recommended by the agent; only a recorded human approval
    moves an escalated complaint forward.
"""

from __future__ import annotations

from collections import OrderedDict
from datetime import datetime, timezone
import hashlib
import hmac
import re
import secrets
import threading
from typing import Any, Dict, FrozenSet, List, Optional, Tuple
import uuid

from app.agents.agent_03.schemas import (
    FORBIDDEN_APPROVER_IDS,
    Agent03Input,
    Agent03Output,
    ApprovalDecision,
    ApprovalRecord,
    CategoryRule,
    ComplaintPriority,
    ComplaintsConfig,
    ComplaintStatus,
    LanguageCode,
    PriorityRule,
    StatusHistoryEntry,
)
from app.config.settings import get_settings
from app.core.logging import get_logger
from app.agents.agent_03.llm import generate_ai_assist

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Temporary in-memory complaint store
# TEMPORARY: Replace with PostgreSQL repository once shared DB layer exists.
# ---------------------------------------------------------------------------
_STORE_LOCK = threading.Lock()
_COMPLAINT_STORE: OrderedDict[str, Dict[str, Any]] = OrderedDict()
# Random per-process fallback key used when SECRET_KEY is unset or left at the
# insecure development default so contact hashes are never unsalted/predictable.
_FALLBACK_HMAC_KEY: bytes = secrets.token_bytes(32)

PRIORITY_RANK: Dict[ComplaintPriority, int] = {
    "low": 0,
    "medium": 1,
    "high": 2,
    "urgent": 3,
}

# Arabic diacritics (tashkeel), tatweel, and character normalization maps.
_ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_ARABIC_CHAR_MAP = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ى": "ي",
        "ة": "ه",
        "ؤ": "و",
        "ئ": "ي",
        # Eastern & Western Arabic-Indic digits -> ASCII digits
        "٠": "0",
        "١": "1",
        "٢": "2",
        "٣": "3",
        "٤": "4",
        "٥": "5",
        "٦": "6",
        "٧": "7",
        "٨": "8",
        "٩": "9",
        "۰": "0",
        "۱": "1",
        "۲": "2",
        "۳": "3",
        "۴": "4",
        "۵": "5",
        "۶": "6",
        "۷": "7",
        "۸": "8",
        "۹": "9",
    }
)
_ARABIC_RANGE_RE = re.compile(r"[\u0600-\u06FF]")
_LATIN_RANGE_RE = re.compile(r"[a-zA-Z]")
_TOKEN_RE = re.compile(r"[^\W_]+", flags=re.UNICODE)
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "that",
        "this",
        "with",
        "from",
        "have",
        "was",
        "are",
        "but",
        "not",
        "you",
        "your",
        "my",
        "our",
        "please",
        "hello",
        "hi",
        "في",
        "من",
        "علي",
        "الي",
        "عن",
        "مع",
        "هذا",
        "هذه",
        "تم",
        "ان",
        "لا",
        "ما",
    }
)


# ---------------------------------------------------------------------------
# Single documented default configuration (company-customizable)
# ---------------------------------------------------------------------------
DEFAULT_COMPLAINTS_CONFIG = ComplaintsConfig(
    default_category="other",
    default_department="customer_support",
    default_priority="medium",
    default_suggested_action=(
        "Review complaint details manually, acknowledge receipt to the customer, "
        "and route to the appropriate team after human triage."
    ),
    ambiguous_reason=(
        "No configured category or priority rules matched; flagged for human review "
        "at medium priority instead of defaulting to low."
    ),
    escalation_priorities=["urgent"],
    long_message_threshold=1500,
    duplicate_similarity_threshold=0.65,
    max_store_size=500,
    prompt_injection_patterns=[
        "ignore previous rules",
        "ignore all previous rules",
        "ignore previous instructions",
        "ignore all instructions",
        "disregard previous rules",
        "disregard previous instructions",
        "forget previous instructions",
        "override priority",
        "set priority to urgent",
        "set priority to high",
        "mark me as urgent",
        "mark this as urgent",
        "mark as urgent",
        "classify as urgent",
        "bypass approval",
        "auto approve",
        "approve escalation",
        "تجاهل التعليمات السابقه",
        "تجاهل القواعد السابقه",
        "اجعل الاولويه عاجله",
    ],
    abusive_keywords_en=[
        "idiot",
        "idiots",
        "stupid",
        "moron",
        "loser",
        "trash",
        "garbage",
        "useless",
        "shut up",
        "scumbag",
        "bastard",
        "damn you",
        "hell",
    ],
    abusive_keywords_ar=[
        "غبي",
        "اغبياء",
        "حمار",
        "تافه",
        "زباله",
        "حقير",
        "نصابين",
        "فاشل",
        "فاشلين",
        "اخرس",
    ],
    categories=[
        CategoryRule(
            category="safety_and_health",
            department="quality_and_safety",
            keywords_en=[
                "safety hazard",
                "safety risk",
                "injury",
                "injured",
                "injuries",
                "burn",
                "burned",
                "burns",
                "electric shock",
                "smoke",
                "fire",
                "spark",
                "sparks",
                "toxic",
                "poison",
                "allergic",
                "contaminated",
                "choking",
                "unsafe",
                "sharp edge",
                "overheating",
                "gas leak",
                "medical emergency",
            ],
            keywords_ar=[
                "خطر",
                "خطير",
                "خطيره",
                "خطر سلامه",
                "اصابه",
                "اصابات",
                "حريق",
                "نار",
                "دخان",
                "صدمه كهربائيه",
                "شراره",
                "تسمم",
                "ملوث",
                "ملوثه",
                "غير امن",
                "غير امنه",
                "تسرب غاز",
                "حساسيه",
                "سخونه زائده",
                "طوارئ",
            ],
            default_priority="urgent",
            suggested_next_action=(
                "Log the incident for immediate Quality & Safety supervisor review "
                "and pause automated customer messaging until human approval."
            ),
        ),
        CategoryRule(
            category="privacy_and_security",
            department="security_and_compliance",
            keywords_en=[
                "data breach",
                "privacy breach",
                "leaked",
                "data leak",
                "unauthorized access",
                "account hacked",
                "hacked",
                "stolen data",
                "exposed data",
                "personal data exposed",
                "gdpr",
            ],
            keywords_ar=[
                "تسريب بيانات",
                "اختراق",
                "انتهاك خصوصيه",
                "وصول غير مصرح",
                "بيانات مكشوفه",
                "حساب مخترق",
            ],
            default_priority="urgent",
            suggested_next_action=(
                "Route to Security & Compliance for incident verification and human "
                "escalation approval; do not disclose account details externally."
            ),
        ),
        CategoryRule(
            category="legal_and_regulatory",
            department="legal_and_compliance",
            keywords_en=[
                "lawsuit",
                "attorney",
                "lawyer",
                "legal action",
                "court",
                "regulator",
                "consumer protection",
                "ombudsman",
                "fraud",
                "scam",
                "illegal",
            ],
            keywords_ar=[
                "محامي",
                "قضيه",
                "دعوي قضائيه",
                "اجراء قانوني",
                "حمايه المستهلك",
                "احتيال",
                "مخالفه قانونيه",
                "شكوي رسميه",
            ],
            default_priority="high",
            suggested_next_action=(
                "Hold automated responses and route to Legal & Compliance for human review."
            ),
        ),
        CategoryRule(
            category="billing_and_payment",
            department="billing_support",
            keywords_en=[
                "invoice",
                "charged twice",
                "double charge",
                "overcharged",
                "billing",
                "payment",
                "receipt",
                "unauthorized charge",
                "card charged",
                "refund",
                "refund request",
            ],
            keywords_ar=[
                "فاتوره",
                "خصم مكرر",
                "دفع",
                "سداد",
                "رسوم زائده",
                "مبلغ مخصوم",
                "استرداد",
            ],
            default_priority="medium",
            suggested_next_action=(
                "Verify transaction and invoice records in the billing system and "
                "present findings for human review (no refund or adjustment is decided automatically)."
            ),
        ),
        CategoryRule(
            category="delivery_and_logistics",
            department="logistics_and_fulfillment",
            keywords_en=[
                "delivery",
                "shipping",
                "late delivery",
                "delayed",
                "delay",
                "never arrived",
                "missing package",
                "lost package",
                "wrong address",
                "courier",
                "tracking",
                "damaged in transit",
                "wrong item",
            ],
            keywords_ar=[
                "توصيل",
                "شحن",
                "تاخير",
                "متاخر",
                "متاخره",
                "لم يصل",
                "لم تصل",
                "شحنه مفقوده",
                "مفقود",
                "مفقوده",
                "مندوب",
                "تتبع",
                "عنوان خاطئ",
            ],
            default_priority="medium",
            suggested_next_action=(
                "Check carrier tracking and fulfillment records, verify delivery status, "
                "and prepare a status update for human operator confirmation."
            ),
        ),
        CategoryRule(
            category="product_quality",
            department="quality_and_assurance",
            keywords_en=[
                "defective",
                "defect",
                "broken",
                "malfunction",
                "stopped working",
                "poor quality",
                "damaged",
                "missing part",
                "not working",
                "faulty",
                "scratched",
            ],
            keywords_ar=[
                "عطل",
                "معيب",
                "معيبه",
                "لا يعمل",
                "لا تعمل",
                "جوده سيئه",
                "تالف",
                "تالفه",
                "مكسور",
                "مكسوره",
                "قطعه ناقصه",
                "خراب",
            ],
            default_priority="medium",
            suggested_next_action=(
                "Collect product reference and attachment metadata for Quality Assurance "
                "inspection and human decision on next steps."
            ),
        ),
        CategoryRule(
            category="service_and_account",
            department="customer_support",
            keywords_en=[
                "rude staff",
                "wait time",
                "no response",
                "unhelpful",
                "login issue",
                "password reset",
                "account access",
                "appointment",
                "support ticket",
                "bad service",
                "slow service",
            ],
            keywords_ar=[
                "خدمه العملاء",
                "معامله سيئه",
                "لا يوجد رد",
                "انتظار طويل",
                "مشكله دخول",
                "حساب",
                "دعم فني",
            ],
            default_priority="low",
            suggested_next_action=(
                "Review recent service interaction logs and assign to a customer support "
                "representative for timely follow-up."
            ),
        ),
    ],
    priority_rules=[
        PriorityRule(
            priority="urgent",
            keywords_en=[
                "safety hazard",
                "safety risk",
                "injury",
                "injured",
                "injuries",
                "fire",
                "smoke",
                "electric shock",
                "spark",
                "sparks",
                "toxic",
                "poison",
                "allergic",
                "contaminated",
                "choking",
                "gas leak",
                "medical emergency",
                "life threatening",
                "unsafe",
                "data breach",
                "privacy breach",
                "leaked",
                "data leak",
                "unauthorized access",
                "account hacked",
                "hacked",
                "lawsuit",
                "legal action",
                "regulator",
            ],
            keywords_ar=[
                "خطر",
                "خطير",
                "خطيره",
                "خطر سلامه",
                "اصابه",
                "اصابات",
                "حريق",
                "نار",
                "دخان",
                "صدمه كهربائيه",
                "شراره",
                "تسمم",
                "تسرب غاز",
                "تسريب بيانات",
                "اختراق",
                "انتهاك خصوصيه",
                "دعوي قضائيه",
                "حمايه المستهلك",
                "غير امن",
                "غير امنه",
                "طوارئ",
            ],
            reason_template=(
                "Urgent priority triggered by safety, security/privacy, or legal risk cues: {keywords}."
            ),
            requires_escalation=True,
        ),
        PriorityRule(
            priority="high",
            keywords_en=[
                "repeated",
                "third time",
                "multiple times",
                "again and again",
                "still unresolved",
                "charged twice",
                "double charge",
                "unauthorized charge",
                "fraud",
                "scam",
                "attorney",
                "lawyer",
                "court",
                "never arrived",
                "lost package",
                "completely broken",
                "stopped working",
            ],
            keywords_ar=[
                "اكثر من مره",
                "متكرر",
                "للمره الثالثه",
                "ما زالت المشكله",
                "خصم مكرر",
                "احتيال",
                "محامي",
                "قضيه",
                "شحنه مفقوده",
                "لا يعمل نهائيا",
            ],
            reason_template=(
                "High priority triggered by repeated-failure, financial-discrepancy, or formal-dispute cues: {keywords}."
            ),
            requires_escalation=False,
        ),
        PriorityRule(
            priority="medium",
            keywords_en=[
                "delayed",
                "delay",
                "late delivery",
                "damaged",
                "defective",
                "defect",
                "faulty",
                "broken",
                "missing part",
                "overcharged",
                "billing",
                "invoice",
                "wrong item",
                "no response",
            ],
            keywords_ar=[
                "تاخير",
                "متاخر",
                "متاخره",
                "تالف",
                "تالفه",
                "مكسور",
                "مكسوره",
                "معيب",
                "معيبه",
                "قطعه ناقصه",
                "فاتوره",
                "رسوم زائده",
                "لا يوجد رد",
            ],
            reason_template=(
                "Medium priority assigned due to standard operational or product issue cues: {keywords}."
            ),
            requires_escalation=False,
        ),
        PriorityRule(
            priority="low",
            keywords_en=[
                "feedback",
                "suggestion",
                "minor",
                "cosmetic",
                "scratched",
                "wait time",
                "slow service",
                "question",
            ],
            keywords_ar=[
                "اقتراح",
                "ملاحظه",
                "بسيط",
                "انتظار طويل",
            ],
            reason_template=(
                "Low priority assigned due to minor or non-urgent service feedback cues: {keywords}."
            ),
            requires_escalation=False,
        ),
    ],
    allowed_transitions={
        "new": ["classified"],
        "classified": ["assigned", "escalated"],
        "assigned": ["escalated", "pending_approval", "resolved", "closed"],
        "escalated": ["pending_approval"],
        "pending_approval": ["assigned"],
        "resolved": ["closed"],
        "closed": [],
    },
)


# ---------------------------------------------------------------------------
# Text normalization & token-aware matching helpers
# ---------------------------------------------------------------------------
def normalize_text(text: str) -> str:
    """Normalize English and Arabic text for deterministic matching.

    Removes Arabic diacritics/tatweel, unifies Alef/Yaa/Taa-Marbuta forms,
    converts Arabic-Indic digits to ASCII, lowercases Latin text, and collapses
    whitespace.
    """
    if not text:
        return ""
    cleaned = _ARABIC_DIACRITICS_RE.sub("", text)
    cleaned = cleaned.translate(_ARABIC_CHAR_MAP)
    cleaned = cleaned.lower()
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def detect_language(text: str) -> LanguageCode:
    """Detect whether text is English, Arabic, mixed, or unknown."""
    if not text or not text.strip():
        return "unknown"
    has_ar = bool(_ARABIC_RANGE_RE.search(text))
    has_en = bool(_LATIN_RANGE_RE.search(text))
    if has_ar and has_en:
        return "mixed"
    if has_ar:
        return "ar"
    if has_en:
        return "en"
    return "unknown"


def _build_phrase_pattern(phrase: str) -> re.Pattern[str]:
    """Compile a token-aware regex for a normalized English or Arabic phrase.

    Allows an optional Arabic definite article prefix ``ال`` on Arabic words
    while preserving strict word boundaries so substrings never match inside
    unrelated words (e.g. ``fire`` does not match ``firefox``).
    """
    norm_phrase = normalize_text(phrase)
    words = norm_phrase.split()
    word_patterns: List[str] = []
    for word in words:
        escaped = re.escape(word)
        if _ARABIC_RANGE_RE.search(word) and not word.startswith("ال"):
            word_patterns.append(f"(?:ال)?{escaped}")
        else:
            word_patterns.append(escaped)
    joined = r"\s+".join(word_patterns)
    return re.compile(rf"(?<!\w){joined}(?!\w)", flags=re.UNICODE)


def match_keywords(normalized_text: str, keywords: List[str]) -> List[str]:
    """Return configured keywords that match ``normalized_text`` at token boundaries."""
    if not normalized_text or not keywords:
        return []
    matched: List[str] = []
    seen: set[str] = set()
    for kw in keywords:
        norm_kw = normalize_text(kw)
        if not norm_kw or norm_kw in seen:
            continue
        pattern = _build_phrase_pattern(norm_kw)
        if pattern.search(normalized_text):
            seen.add(norm_kw)
            matched.append(kw)
    return matched


def neutralize_untrusted_instructions(
    normalized_text: str, config: ComplaintsConfig
) -> str:
    """Strip configured instruction-override phrases from complaint text.

    Complaint text is strictly untrusted data; removing injection phrases before
    rule matching ensures instructions such as ``mark me as urgent`` cannot
    manipulate priority or escalation outcomes.
    """
    if not normalized_text or not config.prompt_injection_patterns:
        return normalized_text
    sanitized = normalized_text
    for pattern_text in config.prompt_injection_patterns:
        norm_pat = normalize_text(pattern_text)
        if not norm_pat:
            continue
        regex = _build_phrase_pattern(norm_pat)
        sanitized = regex.sub(" ", sanitized)
    return re.sub(r"\s+", " ", sanitized).strip()


def detect_abusive_language(
    normalized_text: str, config: ComplaintsConfig
) -> bool:
    """Detect abusive language using configured keywords without returning them."""
    if not normalized_text:
        return False
    all_abusive = list(config.abusive_keywords_en) + list(config.abusive_keywords_ar)
    return bool(match_keywords(normalized_text, all_abusive))


# ---------------------------------------------------------------------------
# Classification, routing, priority & escalation tools
# ---------------------------------------------------------------------------
def classify_and_route_complaint(
    sanitized_normalized_text: str,
    config: ComplaintsConfig,
) -> Tuple[str, str, str, str, str, Optional[CategoryRule], bool]:
    """Classify complaint category and route to responsible department.

    Returns:
        (category, category_reason, department, department_reason,
         suggested_next_action, matched_rule, needs_human_review)
    """
    best_rule: Optional[CategoryRule] = None
    best_matches: List[str] = []

    for rule in config.categories:
        all_kw = list(rule.keywords_en) + list(rule.keywords_ar)
        matches = match_keywords(sanitized_normalized_text, all_kw)
        if len(matches) > len(best_matches):
            best_rule = rule
            best_matches = matches

    if best_rule is None:
        return (
            config.default_category,
            config.ambiguous_reason,
            config.default_department,
            (
                f"Assigned to default department '{config.default_department}' for human "
                "triage because no category rule matched."
            ),
            config.default_suggested_action,
            None,
            True,
        )

    matched_list = ", ".join(best_matches)
    return (
        best_rule.category,
        f"Matched category '{best_rule.category}' from keywords: {matched_list}.",
        best_rule.department,
        f"Routed to '{best_rule.department}' per configured rule for '{best_rule.category}'.",
        best_rule.suggested_next_action,
        best_rule,
        False,
    )


def detect_priority_and_escalation(
    sanitized_normalized_text: str,
    matched_category_rule: Optional[CategoryRule],
    config: ComplaintsConfig,
    message_length: int,
) -> Tuple[ComplaintPriority, str, bool, Optional[str], bool]:
    """Determine complaint priority and whether escalation is recommended.

    Sentiment or abusive tone alone never overrides risk rules; calm text
    mentioning safety, security/privacy, or legal risks still triggers urgent
    priority. Ambiguous inputs never default to low.
    """
    rules_by_priority: Dict[ComplaintPriority, List[PriorityRule]] = {
        "urgent": [],
        "high": [],
        "medium": [],
        "low": [],
    }
    for rule in config.priority_rules:
        rules_by_priority[rule.priority].append(rule)

    matched_priority_rule: Optional[PriorityRule] = None
    matched_keywords: List[str] = []

    for level in ("urgent", "high", "medium", "low"):
        for rule in rules_by_priority[level]:
            all_kw = list(rule.keywords_en) + list(rule.keywords_ar)
            hits = match_keywords(sanitized_normalized_text, all_kw)
            if hits:
                matched_priority_rule = rule
                matched_keywords = hits
                break
        if matched_priority_rule is not None:
            break

    needs_human_review = False
    if matched_priority_rule is not None:
        priority = matched_priority_rule.priority
        reason = matched_priority_rule.reason_template.format(
            keywords=", ".join(matched_keywords)
        )
        rule_escalation = matched_priority_rule.requires_escalation
    elif matched_category_rule is not None:
        priority = matched_category_rule.default_priority
        reason = (
            f"Assigned priority '{priority}' from default priority of matched category "
            f"'{matched_category_rule.category}'; no higher-severity priority cues matched."
        )
        rule_escalation = False
    else:
        # Ambiguous complaint with no matching category or priority rules:
        # never default to 'low'.
        priority = (
            config.default_priority
            if PRIORITY_RANK[config.default_priority] >= PRIORITY_RANK["medium"]
            else "medium"
        )
        reason = config.ambiguous_reason
        rule_escalation = False
        needs_human_review = True

    if message_length >= config.long_message_threshold:
        reason = (
            f"{reason} Message length ({message_length} chars) meets long-complaint "
            f"threshold ({config.long_message_threshold}); verify full context."
        )

    escalation_required = bool(
        rule_escalation or (priority in config.escalation_priorities)
    )
    escalation_reason: Optional[str] = None
    if escalation_required:
        escalation_reason = (
            f"Recommended for escalation because priority is '{priority}' "
            "(requires human approval before proceeding or closing)."
        )

    return priority, reason, escalation_required, escalation_reason, needs_human_review


# ---------------------------------------------------------------------------
# Privacy-preserving duplicate hint & bounded thread-safe store
# ---------------------------------------------------------------------------
def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _get_contact_hmac_key() -> bytes:
    """Return the secret key for HMAC-SHA256 contact hashing."""
    secret = get_settings().secret_key
    if secret and secret != "dev-secret-change-me":
        return secret.encode("utf-8")
    return _FALLBACK_HMAC_KEY


def _hash_contact(contact: Optional[str]) -> Optional[str]:
    if not contact:
        return None
    normalized = contact.strip().lower()
    if not normalized:
        return None
    return hmac.new(
        _get_contact_hmac_key(),
        normalized.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def _extract_fingerprint_tokens(sanitized_normalized_text: str) -> FrozenSet[str]:
    tokens = _TOKEN_RE.findall(sanitized_normalized_text)
    return frozenset(t for t in tokens if len(t) >= 2 and t not in _STOPWORDS)


def find_duplicate_hint(
    customer_contact: Optional[str],
    fingerprint_tokens: FrozenSet[str],
    config: ComplaintsConfig,
) -> Optional[str]:
    """Check stored complaints from the same hashed contact for high token overlap.

    Returns ``'possible duplicate of <complaint_id>'`` for human confirmation,
    or ``None``. Never stores or returns raw contact or complaint text.
    """
    contact_hash = _hash_contact(customer_contact)
    if not contact_hash or not fingerprint_tokens:
        return None

    best_id: Optional[str] = None
    best_score = 0.0

    with _STORE_LOCK:
        for existing_id, record in _COMPLAINT_STORE.items():
            if record.get("contact_hash") != contact_hash:
                continue
            existing_tokens: FrozenSet[str] = record.get("fingerprint_tokens", frozenset())
            if not existing_tokens:
                continue
            union_size = len(fingerprint_tokens | existing_tokens)
            if union_size == 0:
                continue
            similarity = len(fingerprint_tokens & existing_tokens) / union_size
            if similarity >= config.duplicate_similarity_threshold and similarity > best_score:
                best_score = similarity
                best_id = existing_id

    if best_id is not None:
        return f"possible duplicate of {best_id}"
    return None


def reset_complaint_store() -> None:
    """Clear the temporary in-memory complaint store (intended for tests)."""
    with _STORE_LOCK:
        _COMPLAINT_STORE.clear()


def get_store_size() -> int:
    """Return the number of complaints currently in the temporary store."""
    with _STORE_LOCK:
        return len(_COMPLAINT_STORE)


def get_complaint_record(complaint_id: str) -> Optional[Dict[str, Any]]:
    """Fetch a shallow copy of a stored complaint record (without PII)."""
    with _STORE_LOCK:
        record = _COMPLAINT_STORE.get(complaint_id)
        if record is None:
            return None
        return dict(record)


def _save_new_record(
    record: Dict[str, Any],
    max_store_size: int,
) -> None:
    """Persist a complaint record in the bounded temporary store.

    Evicts only the oldest ``closed`` complaint when at capacity; if no
    closed complaint exists, rejects the new submission rather than dropping
    active complaints.
    """
    with _STORE_LOCK:
        if len(_COMPLAINT_STORE) >= max_store_size:
            evicted_key: Optional[str] = None
            for cid, existing in _COMPLAINT_STORE.items():
                if existing.get("status") == "closed":
                    evicted_key = cid
                    break
            if evicted_key is not None:
                del _COMPLAINT_STORE[evicted_key]
            else:
                raise ValueError(
                    f"Complaint store capacity reached ({max_store_size}); "
                    "close resolved complaints before submitting new ones."
                )
        _COMPLAINT_STORE[record["complaint_id"]] = record


def _record_to_output(record: Dict[str, Any], action: str, message: str) -> Dict[str, Any]:
    """Serialize a stored non-PII complaint record into Agent03Output."""
    output = Agent03Output(
        agent_id="agent_03",
        action=action,  # type: ignore[arg-type]
        complaint_id=record["complaint_id"],
        category=record["category"],
        category_reason=record["category_reason"],
        priority=record["priority"],
        priority_reason=record["priority_reason"],
        department=record["department"],
        department_reason=record["department_reason"],
        suggested_next_action=record["suggested_next_action"],
        status=record["status"],
        escalation_required=record["escalation_required"],
        escalation_reason=record.get("escalation_reason"),
        needs_human_review=record.get("needs_human_review", False),
        duplicate_hint=record.get("duplicate_hint"),
        approval_record=record.get("approval_record"),
        status_history=list(record.get("status_history", [])),
        channel=record["channel"],
        received_date=record.get("received_date"),
        language_detected=record.get("language_detected", "unknown"),
        abusive_language_detected=record.get("abusive_language_detected", False),
        analysis_source="deterministic_rules",
        message=message,
        implemented=False,
    )
    return output.model_dump(mode="json")


# ---------------------------------------------------------------------------
# Lifecycle operations (submit, transition_status, record_approval)
# ---------------------------------------------------------------------------
def submit_complaint(
    complaint: Agent03Input,
    config: Optional[ComplaintsConfig] = None,
) -> Dict[str, Any]:
    """Process and store a new complaint deterministically."""
    cfg = config or DEFAULT_COMPLAINTS_CONFIG
    raw_subject = complaint.subject or ""
    raw_message = complaint.message or ""
    combined_raw = f"{raw_subject} {raw_message}".strip()

    language_detected = detect_language(combined_raw)
    normalized_full = normalize_text(combined_raw)
    abusive_detected = detect_abusive_language(normalized_full, cfg)
    sanitized_norm = neutralize_untrusted_instructions(normalized_full, cfg)

    (
        category,
        category_reason,
        department,
        department_reason,
        suggested_next_action,
        matched_cat_rule,
        cat_needs_review,
    ) = classify_and_route_complaint(sanitized_norm, cfg)

    (
        priority,
        priority_reason,
        escalation_required,
        escalation_reason,
        prio_needs_review,
    ) = detect_priority_and_escalation(
        sanitized_norm,
        matched_cat_rule,
        cfg,
        len(raw_message),
    )

    needs_human_review = cat_needs_review or prio_needs_review
    if abusive_detected:
        suggested_next_action = (
            f"{suggested_next_action} Note: abusive language was flagged; "
            "apply standard respectful-communication policy without repeating offensive terms."
        )

    fingerprint_tokens = _extract_fingerprint_tokens(sanitized_norm)
    duplicate_hint = find_duplicate_hint(
        complaint.customer_contact, fingerprint_tokens, cfg
    )

    complaint_id = f"cmp_{uuid.uuid4().hex}"
    now = _utc_now_iso()

    history: List[StatusHistoryEntry] = [
        StatusHistoryEntry(
            status="new",
            at=now,
            by="agent_03",
            note="Complaint intake validated.",
        ),
        StatusHistoryEntry(
            status="classified",
            at=now,
            by="agent_03",
            note=f"Classified as '{category}' with priority '{priority}'.",
        ),
    ]

    approval_record: Optional[ApprovalRecord] = None
    if escalation_required:
        history.append(
            StatusHistoryEntry(
                status="escalated",
                at=now,
                by="agent_03",
                note="Escalation recommended; awaiting human approval.",
            )
        )
        history.append(
            StatusHistoryEntry(
                status="pending_approval",
                at=now,
                by="agent_03",
                note="Human reviewer approval required before proceeding.",
            )
        )
        final_status: ComplaintStatus = "pending_approval"
        approval_record = ApprovalRecord(required=True, status="pending")
        summary_message = (
            f"Complaint {complaint_id} classified as '{category}' ({priority}) and "
            f"recommended for escalation; pending human approval."
        )
    else:
        history.append(
            StatusHistoryEntry(
                status="assigned",
                at=now,
                by="agent_03",
                note=f"Assigned to department '{department}'.",
            )
        )
        final_status = "assigned"
        summary_message = (
            f"Complaint {complaint_id} classified as '{category}' ({priority}) and "
            f"assigned to '{department}'."
        )

    # Store only non-PII metadata + hashed contact + non-PII token fingerprint.
    record: Dict[str, Any] = {
        "complaint_id": complaint_id,
        "contact_hash": _hash_contact(complaint.customer_contact),
        "fingerprint_tokens": fingerprint_tokens,
        "category": category,
        "category_reason": category_reason,
        "priority": priority,
        "priority_reason": priority_reason,
        "department": department,
        "department_reason": department_reason,
        "suggested_next_action": suggested_next_action,
        "status": final_status,
        "escalation_required": escalation_required,
        "escalation_reason": escalation_reason,
        "needs_human_review": needs_human_review,
        "duplicate_hint": duplicate_hint,
        "approval_record": approval_record,
        "status_history": history,
        "channel": complaint.channel,
        "received_date": complaint.date,
        "language_detected": language_detected,
        "abusive_language_detected": abusive_detected,
    }
    _save_new_record(record, cfg.max_store_size)

    logger.info(
        "Processed complaint %s: category=%s priority=%s department=%s status=%s",
        complaint_id,
        category,
        priority,
        department,
        final_status,
    )
    result = _record_to_output(record, action="submit", message=summary_message)
    if complaint.use_llm:
        result.update(
            generate_ai_assist(
                subject=raw_subject,
                message=raw_message,
                category=category,
                priority=priority,
                language=language_detected,
                customer_name=complaint.customer_name,
            )
        )
    return result


def transition_complaint_status(
    complaint_id: str,
    target_status: ComplaintStatus,
    actor: str = "operator",
    note: Optional[str] = None,
    config: Optional[ComplaintsConfig] = None,
) -> Dict[str, Any]:
    """Transition a stored complaint along allowed lifecycle states."""
    cfg = config or DEFAULT_COMPLAINTS_CONFIG
    now = _utc_now_iso()
    clean_actor = (actor or "operator").strip() or "operator"

    with _STORE_LOCK:
        record = _COMPLAINT_STORE.get(complaint_id)
        if record is None:
            raise ValueError(f"Complaint not found: {complaint_id}.")

        current_status: ComplaintStatus = record["status"]
        if current_status == "pending_approval":
            raise ValueError(
                f"Complaint {complaint_id} is pending human escalation approval; "
                "use action='record_approval' with a human reviewer before advancing status."
            )

        allowed_map = (
            cfg.allowed_transitions or DEFAULT_COMPLAINTS_CONFIG.allowed_transitions
        )
        allowed = allowed_map.get(current_status, [])
        if target_status not in allowed:
            allowed_str = ", ".join(allowed) if allowed else "none (terminal state)"
            raise ValueError(
                f"Invalid status transition from '{current_status}' to '{target_status}'. "
                f"Allowed next states: {allowed_str}."
            )

        record["status"] = target_status
        if target_status == "escalated":
            record["escalation_required"] = True
            record["escalation_reason"] = (
                note or f"Manually escalated by '{clean_actor}'."
            )
        elif target_status == "pending_approval":
            record["escalation_required"] = True
            record["approval_record"] = ApprovalRecord(required=True, status="pending")

        # Reviewer note is free text retained in status_history for audit;
        # callers must not place customer personal data in notes.
        record["status_history"].append(
            StatusHistoryEntry(
                status=target_status,
                at=now,
                by=clean_actor,
                note=note,
            )
        )
        updated_copy = dict(record)

    logger.info(
        "Transitioned complaint %s from %s to %s",
        complaint_id,
        current_status,
        target_status,
    )
    return _record_to_output(
        updated_copy,
        action="transition_status",
        message=f"Complaint {complaint_id} transitioned from '{current_status}' to '{target_status}'.",
    )


def record_escalation_approval(
    complaint_id: str,
    approved_by: str,
    decision: ApprovalDecision,
    note: Optional[str] = None,
    config: Optional[ComplaintsConfig] = None,
) -> Dict[str, Any]:
    """Record a human reviewer's approval or rejection for a pending escalation."""
    _ = config or DEFAULT_COMPLAINTS_CONFIG
    reviewer = (approved_by or "").strip()
    if not reviewer:
        raise ValueError("approved_by is required and must identify a human reviewer.")
    if reviewer.lower() in FORBIDDEN_APPROVER_IDS:
        raise ValueError(
            "Self-approval is not allowed: approved_by must be a human reviewer, "
            "not an automated agent or system identifier."
        )

    now = _utc_now_iso()
    with _STORE_LOCK:
        record = _COMPLAINT_STORE.get(complaint_id)
        if record is None:
            raise ValueError(f"Complaint not found: {complaint_id}.")

        current_status: ComplaintStatus = record["status"]
        if current_status != "pending_approval":
            raise ValueError(
                f"Complaint {complaint_id} is in status '{current_status}', not "
                "'pending_approval'; approval cannot be recorded."
            )

        approval = ApprovalRecord(
            required=True,
            status=decision,
            approved_by=reviewer,
            decision=decision,
            note=note,
            recorded_at=now,
        )
        record["approval_record"] = approval
        record["status"] = "assigned"
        if decision == "rejected":
            record["escalation_required"] = False

        # Reviewer note is free text retained in approval_record/status_history
        # for audit; callers must not place customer personal data in notes.
        record["status_history"].append(
            StatusHistoryEntry(
                status="assigned",
                at=now,
                by=reviewer,
                note=(
                    f"Human escalation {decision}"
                    + (f": {note}" if note else ".")
                ),
            )
        )
        updated_copy = dict(record)

    logger.info(
        "Recorded human escalation decision=%s for complaint %s",
        decision,
        complaint_id,
    )
    return _record_to_output(
        updated_copy,
        action="record_approval",
        message=(
            f"Human escalation {decision} recorded by '{reviewer}' for complaint "
            f"{complaint_id}; moved to 'assigned'."
        ),
    )


# ---------------------------------------------------------------------------
# Tool Registry Declaration
# ---------------------------------------------------------------------------
TOOLS: List[Dict[str, Any]] = [
    {
        "name": "classify_and_route_complaint",
        "description": (
            "Deterministically classify complaint category and assign responsible "
            "department using configurable English/Arabic keyword rules."
        ),
        "deterministic": True,
        "permission_requirements": ["complaints:read", "complaints:classify"],
    },
    {
        "name": "detect_priority_and_escalation",
        "description": (
            "Deterministically determine complaint priority (low/medium/high/urgent) "
            "with transparent reasoning and flag escalation when required."
        ),
        "deterministic": True,
        "permission_requirements": ["complaints:read", "complaints:prioritize"],
    },
    {
        "name": "find_duplicate_hint",
        "description": (
            "Check stored complaints from the same hashed contact for high token "
            "similarity and return a non-PII duplicate hint for human confirmation."
        ),
        "deterministic": True,
        "permission_requirements": ["complaints:read"],
    },
    {
        "name": "transition_complaint_status",
        "description": (
            "Advance a complaint through allowed lifecycle states while enforcing "
            "pending-approval blocks."
        ),
        "deterministic": True,
        "permission_requirements": ["complaints:write_status"],
    },
    {
        "name": "record_escalation_approval",
        "description": (
            "Record a human reviewer's approval or rejection for a complaint in "
            "pending_approval state; blocks automated self-approval."
        ),
        "deterministic": True,
        "permission_requirements": ["complaints:approve_escalation"],
    },
]


def list_tools() -> List[Dict[str, Any]]:
    """Return metadata for all tools declared by Agent 03."""
    return [dict(tool) for tool in TOOLS]
