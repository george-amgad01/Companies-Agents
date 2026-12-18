"""Agent 04 (CV & Role) deterministic screening tools.

IMPORTANT:
- Scoring tools are strictly deterministic. An optional, opt-in AI summary
  (use_llm) can add advisory text only; it never changes score or ranking,
  and contact details are removed before anything is sent.
- Never log raw CV text or candidate personal details (name, email, phone).
- Scoring relies ONLY on skills, relevant experience, and job-description
  keyword overlap. Demographic or personal attributes are never scored.
"""

from __future__ import annotations

import datetime
import io
import re
import zipfile
from pathlib import Path
from typing import Any, Literal, Optional

import docx
from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError

from app.agents.agent_04.schemas import (
    ALLOWED_CV_EXTENSIONS,
    DEFAULT_CONSIDER_THRESHOLD,
    DEFAULT_RECOMMEND_THRESHOLD,
    HUMAN_REVIEW_NOTICE,
    THRESHOLD_CONSIDER_BAND,
    CandidateEvaluationReport,
    CandidateInfo,
    CriterionScore,
    CVDocumentInput,
    JobDescriptionInput,
    RecommendationDetail,
    ScoreBreakdown,
    ScoringConfig,
    decode_cv_base64,
)
from app.agents.agent_04.llm import generate_ai_summary
from app.core.logging import get_logger

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Configurable skill aliases & stopword vocabularies (easy to extend)
# ---------------------------------------------------------------------------
SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "python": ("python", "بايثون"),
    "javascript": ("js", "javascript", "java script", "ecmascript", "جافاسكربت", "جافا سكريبت"),
    "typescript": ("ts", "typescript", "تايب سكربت"),
    "java": ("java", "جافا"),
    "c": ("c",),
    "c++": ("c++", "cpp"),
    "c#": ("c#", "csharp", "c sharp"),
    "r": ("r",),
    "go": ("go", "golang"),
    "nodejs": ("node", "nodejs", "node.js", "نود جي اس"),
    "react": ("react", "reactjs", "react.js", "رياكت"),
    "angular": ("angular", "angularjs", "انجولار"),
    "vue": ("vue", "vuejs", "vue.js"),
    "flask": ("flask", "فلاسك"),
    "django": ("django", "جانغو"),
    "fastapi": ("fastapi", "fast api"),
    "sql": ("sql", "اس كيو ال"),
    "postgresql": ("postgres", "postgresql", "psql", "بوستجرس"),
    "mysql": ("mysql", "ماي اس كيو ال"),
    "mongodb": ("mongodb", "mongo", "مونجو"),
    "redis": ("redis", "ريديس"),
    "docker": ("docker", "دوكر"),
    "kubernetes": ("k8s", "kubernetes", "كوبرنيتس"),
    "git": ("git", "جيت"),
    "aws": ("aws", "amazon web services"),
    "azure": ("azure", "microsoft azure"),
    "gcp": ("gcp", "google cloud", "google cloud platform"),
    "linux": ("linux", "لينكس"),
    "rest api": ("rest", "rest api", "restful", "restful api", "واجهات برمجة التطبيقات"),
    "machine learning": ("ml", "machine learning", "تعلم الاله", "التعلم الالي"),
    "deep learning": ("dl", "deep learning", "التعلم العميق"),
    "artificial intelligence": ("ai", "artificial intelligence", "الذكاء الاصطناعي"),
    "data analysis": ("data analysis", "data analytics", "تحليل البيانات"),
    "pandas": ("pandas", "بانداس"),
    "excel": ("excel", "microsoft excel", "اكسل"),
    "power bi": ("power bi", "powerbi", "باور بي اي"),
    "project management": ("project management", "اداره المشاريع"),
    "agile": ("agile", "scrum", "اجايل", "سكرم"),
    "communication": ("communication", "مهارات التواصل", "التواصل"),
    "accounting": ("accounting", "المحاسبه"),
    "hr": ("hr", "human resources", "الموارد البشريه"),
}

_STOPWORDS: frozenset[str] = frozenset(
    {
        # English
        "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
        "have", "in", "is", "it", "of", "on", "or", "our", "that", "the",
        "their", "this", "to", "we", "will", "with", "you", "your", "using",
        "build", "role", "job", "work", "team", "experience", "years", "year",
        "strong", "good", "required", "preferred", "skills", "knowledge",
        # Arabic (normalized)
        "في", "من", "الي", "علي", "عن", "مع", "او", "و", "ان", "التي", "الذي",
        "هذا", "هذه", "ذلك", "هو", "هي", "نحن", "انت", "خبره", "عمل", "فريق",
        "مهارات", "مطلوب", "يفضل", "سنوات", "سنه", "مجال", "بناء", "تطوير",
    }
)

_ARABIC_DIGITS_MAP = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

_MONTH_MAP: dict[str, int] = {
    "jan": 1, "january": 1, "يناير": 1, "كانون الثاني": 1,
    "feb": 2, "february": 2, "فبراير": 2, "شباط": 2,
    "mar": 3, "march": 3, "مارس": 3, "اذار": 3,
    "apr": 4, "april": 4, "ابريل": 4, "نيسان": 4,
    "may": 5, "مايو": 5, "ايار": 5,
    "jun": 6, "june": 6, "يونيو": 6, "حزيران": 6,
    "jul": 7, "july": 7, "يوليو": 7, "تموز": 7,
    "aug": 8, "august": 8, "اغسطس": 8, "اب": 8,
    "sep": 9, "sept": 9, "september": 9, "سبتمبر": 9, "ايلول": 9,
    "oct": 10, "october": 10, "اكتوبر": 10, "تشرين الاول": 10,
    "nov": 11, "november": 11, "نوفمبر": 11, "تشرين الثاني": 11,
    "dec": 12, "december": 12, "ديسمبر": 12, "كانون الاول": 12,
}

_EDUCATION_MARKERS: tuple[str, ...] = (
    "bachelor", "b.sc", "bsc", "b.eng", "master", "m.sc", "msc", "mba",
    "phd", "doctorate", "university", "college", "faculty", "high school",
    "diploma", "degree", "graduation", "graduated", "student",
    "بكالوريوس", "ماجستير", "دكتوراه", "جامعه", "كليه", "دبلوم", "ثانويه",
    "تخرج", "طالب", "دراسه",
)

_SINGLE_CHAR_EXCLUDE_PREFIXES: frozenset[str] = frozenset(
    {
        "option", "grade", "section", "part", "plan", "vitamin", "type",
        "class", "appendix", "figure", "table", "level", "category", "group",
        "item", "phase", "step", "tier", "model", "version", "series",
    }
)


# ---------------------------------------------------------------------------
# Text normalization & language helpers
# ---------------------------------------------------------------------------
def normalize_text(text: str) -> str:
    """Normalize Arabic variants/digits and collapse whitespace (keeps ASCII case)."""
    normalized = text.translate(_ARABIC_DIGITS_MAP)
    # Remove Arabic diacritics (tashkeel) and tatweel
    normalized = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", normalized)
    # Normalize common Arabic letter variants for consistent matching
    normalized = normalized.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    normalized = normalized.replace("ى", "ي").replace("ة", "ه")
    return normalized


def detect_language(text: str) -> Literal["en", "ar", "mixed", "unknown"]:
    """Detect whether CV text is English, Arabic, mixed, or unknown."""
    # Ignore email addresses and URLs so an Arabic CV with an email stays "ar".
    cleaned = re.sub(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", " ", text)
    cleaned = re.sub(r"https?://\S+", " ", cleaned)
    arabic_chars = len(re.findall(r"[\u0600-\u06FF]", cleaned))
    latin_chars = len(re.findall(r"[A-Za-z]", cleaned))
    total = arabic_chars + latin_chars
    if total == 0:
        return "unknown"
    if arabic_chars >= 5 and latin_chars >= 5:
        smaller = min(arabic_chars, latin_chars)
        if smaller / total >= 0.12:
            return "mixed"
    if arabic_chars > latin_chars:
        return "ar"
    if latin_chars > 0:
        return "en"
    return "unknown"


# ---------------------------------------------------------------------------
# 1. File text extraction
# ---------------------------------------------------------------------------
def _extract_pdf_text(file_bytes: bytes) -> str:
    if b"%PDF-" not in file_bytes[:1024]:
        raise ValueError("File content does not match .pdf format (missing %PDF- header).")
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
    except PdfReadError as exc:
        raise ValueError("Unable to read PDF file: file appears corrupted or invalid.") from exc
    except Exception as exc:
        raise ValueError("Unable to read PDF file: file appears corrupted or invalid.") from exc

    if reader.is_encrypted:
        try:
            decrypted = reader.decrypt("")
        except Exception as exc:
            raise ValueError("PDF file is password-protected and cannot be read.") from exc
        if not decrypted:
            raise ValueError("PDF file is password-protected and cannot be read.")

    try:
        pages_text = [(page.extract_text() or "").strip() for page in reader.pages]
    except FileNotDecryptedError as exc:
        raise ValueError("PDF file is password-protected and cannot be read.") from exc
    except Exception as exc:
        raise ValueError("Unable to extract text from PDF: file appears corrupted.") from exc

    combined = "\n".join(p for p in pages_text if p)
    if not combined.strip():
        raise ValueError(
            "PDF contains no extractable text (it may be scanned or image-only; OCR is not enabled)."
        )
    return combined


def _extract_docx_text(file_bytes: bytes) -> str:
    if file_bytes.lstrip()[:5].startswith(b"%PDF-"):
        raise ValueError("File content does not match .docx format (appears to be a PDF).")
    buf = io.BytesIO(file_bytes)
    if not zipfile.is_zipfile(buf):
        raise ValueError("File content does not match .docx format (invalid archive).")
    buf.seek(0)
    try:
        with zipfile.ZipFile(buf) as zf:
            if "word/document.xml" not in zf.namelist():
                raise ValueError(
                    "File content does not match .docx format (missing word/document.xml)."
                )
    except zipfile.BadZipFile as exc:
        raise ValueError("Unable to read DOCX file: archive is corrupted.") from exc

    buf.seek(0)
    try:
        document = docx.Document(buf)
    except Exception as exc:
        raise ValueError("Unable to read DOCX file: document structure is corrupted.") from exc

    parts: list[str] = []
    for para in document.paragraphs:
        txt = para.text.strip()
        if txt:
            parts.append(txt)
    for table in document.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                parts.append(" | ".join(dict.fromkeys(row_cells)))

    combined = "\n".join(parts)
    if not combined.strip():
        raise ValueError("DOCX file contains no extractable text.")
    return combined


def _extract_txt_text(file_bytes: bytes) -> str:
    stripped_head = file_bytes.lstrip()
    if (
        stripped_head[:5].startswith(b"%PDF-")
        or file_bytes[:4] == b"PK\x03\x04"
        or file_bytes[:2] == b"MZ"
        or b"\x00" in file_bytes[:4096]
    ):
        raise ValueError("File content appears to be binary or another format rather than plain .txt.")

    decoded_text: Optional[str] = None
    for encoding in ("utf-8", "utf-8-sig", "cp1256"):
        try:
            decoded_text = file_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if decoded_text is None:
        raise ValueError("Unable to decode TXT file (tried utf-8, utf-8-sig, cp1256).")

    decoded_text = decoded_text.lstrip("\ufeff").strip()
    if not decoded_text:
        raise ValueError("CV text is empty.")
    return decoded_text


def extract_text_from_file_bytes(file_bytes: bytes, filename: str) -> str:
    """Extract plain text from PDF, DOCX, or TXT bytes with strict validation."""
    if not file_bytes:
        raise ValueError("CV file is empty (0 bytes).")

    ext = Path(filename.strip()).suffix.lower()
    if ext not in ALLOWED_CV_EXTENSIONS:
        raise ValueError(
            f"Unsupported file extension '{ext or '(none)'}'. Allowed: {', '.join(ALLOWED_CV_EXTENSIONS)}."
        )

    if ext == ".pdf":
        text = _extract_pdf_text(file_bytes)
    elif ext == ".docx":
        text = _extract_docx_text(file_bytes)
    else:
        text = _extract_txt_text(file_bytes)

    logger.debug("Extracted %d characters from %s file", len(text), ext)
    return text


def extract_cv_text(cv: CVDocumentInput) -> str:
    """Resolve text from a validated CVDocumentInput (text or base64 file)."""
    if cv.cv_file_base64 and cv.cv_filename:
        raw_bytes = decode_cv_base64(cv.cv_file_base64)
        return extract_text_from_file_bytes(raw_bytes, cv.cv_filename)
    if cv.cv_text and cv.cv_text.strip():
        return cv.cv_text.strip()
    raise ValueError("CV has no readable text content.")


# ---------------------------------------------------------------------------
# 2. Skill matching & extraction (token-aware, alias-driven)
# ---------------------------------------------------------------------------
def _build_alias_lookup() -> dict[str, tuple[str, tuple[str, ...]]]:
    """Map normalized alias/canonical strings -> (canonical_key, all_terms)."""
    lookup: dict[str, tuple[str, tuple[str, ...]]] = {}
    for canonical, aliases in SKILL_ALIASES.items():
        norm_aliases = tuple(dict.fromkeys(normalize_text(a).casefold() for a in (canonical, *aliases)))
        for term in norm_aliases:
            lookup[term] = (canonical, norm_aliases)
    return lookup


_ALIAS_LOOKUP = _build_alias_lookup()


def _term_in_text(term: str, raw_normalized_text: str, lower_normalized_text: str) -> bool:
    """Check whether a skill term appears as a whole token (never substring false positives)."""
    norm_term = normalize_text(term).strip().casefold()
    if not norm_term:
        return False

    # Special safe handling for single-letter ASCII skills like "C" and "R"
    arabic_word_chars = r"\u0621-\u064A\u0660-\u0669\u0671-\u06D3"
    if len(norm_term) == 1 and norm_term.isascii() and norm_term.isalpha():
        upper_char = norm_term.upper()
        pattern = re.compile(
            rf"(?<![A-Za-z0-9_+#.{arabic_word_chars}-])"
            rf"({re.escape(norm_term)}|{re.escape(upper_char)})"
            rf"(?![A-Za-z0-9_+#.{arabic_word_chars}-])"
        )
        for match in pattern.finditer(raw_normalized_text):
            matched_char = match.group(1)
            prefix = raw_normalized_text[max(0, match.start() - 25) : match.start()].strip().lower()
            last_word = prefix.split()[-1] if prefix.split() else ""
            if last_word in _SINGLE_CHAR_EXCLUDE_PREFIXES:
                continue
            suffix = raw_normalized_text[match.end() : match.end() + 20].lower()
            has_lang_context = bool(
                re.match(r"^\s+(?:programming|language|lang|studio|developer)\b", suffix)
            )
            if matched_char.isupper() or has_lang_context:
                return True
        return False

    escaped = re.escape(norm_term)
    left_dot_guard = "" if norm_term.startswith(".") else r"(?<![A-Za-z0-9_]\.)"
    pattern = re.compile(
        rf"(?<![A-Za-z0-9_+#{arabic_word_chars}]){left_dot_guard}"
        rf"{escaped}"
        rf"(?![A-Za-z0-9_+#{arabic_word_chars}]|\.[A-Za-z0-9_])"
    )
    return bool(pattern.search(lower_normalized_text))


def _terms_for_skill(skill: str) -> tuple[str, ...]:
    norm = normalize_text(skill).strip().casefold()
    if norm in _ALIAS_LOOKUP:
        _, aliases = _ALIAS_LOOKUP[norm]
        return aliases
    return (norm,)


def match_skills(
    cv_text: str,
    target_skills: list[str],
) -> tuple[list[str], list[str]]:
    """Return (matched, missing) lists preserving the company's skill names."""
    raw_norm = normalize_text(cv_text)
    lower_norm = raw_norm.casefold()

    matched: list[str] = []
    missing: list[str] = []
    for skill in target_skills:
        terms = _terms_for_skill(skill)
        if any(_term_in_text(term, raw_norm, lower_norm) for term in terms):
            matched.append(skill)
        else:
            missing.append(skill)
    return matched, missing


def extract_all_skills(
    cv_text: str,
    job_skills: Optional[list[str]] = None,
) -> list[str]:
    """Extract recognized skills from the CV (aliases + job-specific skills)."""
    raw_norm = normalize_text(cv_text)
    lower_norm = raw_norm.casefold()

    found: list[str] = []
    seen_keys: set[str] = set()

    # Check job-defined skills first so their preferred labels are preserved
    for skill in job_skills or []:
        norm = normalize_text(skill).strip().casefold()
        canonical = _ALIAS_LOOKUP[norm][0] if norm in _ALIAS_LOOKUP else norm
        if canonical in seen_keys:
            continue
        if any(_term_in_text(t, raw_norm, lower_norm) for t in _terms_for_skill(skill)):
            found.append(skill)
            seen_keys.add(canonical)

    # Check the known skill vocabulary
    for canonical, aliases in SKILL_ALIASES.items():
        if canonical in seen_keys:
            continue
        terms = tuple(dict.fromkeys(normalize_text(a).casefold() for a in (canonical, *aliases)))
        if any(_term_in_text(t, raw_norm, lower_norm) for t in terms):
            found.append(canonical)
            seen_keys.add(canonical)

    return found


# ---------------------------------------------------------------------------
# 3. Experience estimation (date-range overlap merging + explicit statements)
# ---------------------------------------------------------------------------
def _parse_date_token(token: str, today: datetime.date, is_end: bool) -> Optional[int]:
    """Parse a date token into an integer month index (year * 12 + month - 1)."""
    cleaned = normalize_text(token).strip().lower()
    cleaned = re.sub(r"[,.]", " ", cleaned).strip()

    if cleaned in {
        "present", "current", "now", "today", "till date", "to date", "ongoing",
        "الان", "حتي الان", "الحالي", "حاليا", "الي الان",
    }:
        return today.year * 12 + (today.month - 1)

    # MM/YYYY or YYYY/MM or MM-YYYY
    m_slash = re.fullmatch(r"(\d{1,2})[/\-](\d{4})", cleaned)
    if m_slash:
        month, year = int(m_slash.group(1)), int(m_slash.group(2))
        if 1 <= month <= 12 and 1970 <= year <= today.year + 1:
            return year * 12 + (month - 1)

    m_iso = re.fullmatch(r"(\d{4})[/\-](\d{1,2})", cleaned)
    if m_iso:
        year, month = int(m_iso.group(1)), int(m_iso.group(2))
        if 1 <= month <= 12 and 1970 <= year <= today.year + 1:
            return year * 12 + (month - 1)

    # Month name + Year (English or Arabic)
    m_word = re.fullmatch(r"([a-z\u0600-\u06ff]+(?:\s+[a-z\u0600-\u06ff]+)?)\s+(\d{4})", cleaned)
    if m_word:
        month_name, year_str = m_word.group(1).strip(), m_word.group(2)
        year = int(year_str)
        month = _MONTH_MAP.get(month_name)
        if month and 1970 <= year <= today.year + 1:
            return year * 12 + (month - 1)

    # Year only
    m_year = re.fullmatch(r"(\d{4})", cleaned)
    if m_year:
        year = int(m_year.group(1))
        if 1970 <= year <= today.year + 1:
            month = 12 if is_end else 1
            return year * 12 + (month - 1)

    return None


def _is_education_segment(segment: str) -> bool:
    lower = normalize_text(segment).casefold()
    return any(marker in lower for marker in _EDUCATION_MARKERS)


def _merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not intervals:
        return []
    sorted_iv = sorted(intervals, key=lambda pair: (pair[0], pair[1]))
    merged: list[tuple[int, int]] = [sorted_iv[0]]
    for start, end in sorted_iv[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end + 1:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def extract_experience_years(
    text: str,
    today: Optional[datetime.date] = None,
) -> tuple[Optional[float], str]:
    """Estimate relevant work experience years without double-counting overlaps."""
    ref_today = today or datetime.date.today()
    norm = normalize_text(text)

    # 1. Collect explicit year statements
    explicit_values: list[float] = []
    explicit_patterns = [
        r"(?<!\d)(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?(?:work\s+|professional\s+|relevant\s+)?(?:experience|exp)\b",
        r"\b(?:experience|experienced)\s*(?:of|:)?\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b",
        r"(?:خبره)\s*(?:لمده|تزيد عن|اكثر من|حوالي|نحو|:)?\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:سنوات|سنه|اعوام|عام)",
        r"(\d+(?:\.\d+)?)\s*\+?\s*(?:سنوات|سنه|اعوام|عام)\s+(?:من\s+)?(?:الخبره|خبره)",
    ]
    for pat in explicit_patterns:
        for match in re.finditer(pat, norm, flags=re.IGNORECASE):
            val = float(match.group(1))
            if 0.0 < val <= 50.0:
                explicit_values.append(val)

    # 2. Collect work date-range intervals (excluding obvious education segments)
    date_part = (
        r"(?:"
        r"(?:[A-Za-z\u0600-\u06FF]+(?:\s+[A-Za-z\u0600-\u06FF]+)?\s+\d{4})"
        r"|(?:\d{1,2}[/\-]\d{4})"
        r"|(?:\d{4}[/\-]\d{1,2})"
        r"|(?:\d{4})"
        r")"
    )
    end_part = (
        rf"(?:{date_part}|present|current|now|today|till date|to date|ongoing|"
        r"الان|حتي الان|الحالي|حاليا|الي الان)"
    )
    range_pattern = re.compile(
        rf"({date_part})\s*(?:-|–|—|to|until|حتي|الي)\s*({end_part})",
        flags=re.IGNORECASE,
    )

    intervals: list[tuple[int, int]] = []
    for segment in re.split(r"[\n|;]+", norm):
        if not segment.strip() or _is_education_segment(segment):
            continue
        for match in range_pattern.finditer(segment):
            start_idx = _parse_date_token(match.group(1), ref_today, is_end=False)
            end_idx = _parse_date_token(match.group(2), ref_today, is_end=True)
            if start_idx is not None and end_idx is not None and start_idx <= end_idx:
                # Cap end date at reference today
                today_idx = ref_today.year * 12 + (ref_today.month - 1)
                end_idx = min(end_idx, today_idx)
                if start_idx <= end_idx:
                    intervals.append((start_idx, end_idx))

    merged = _merge_intervals(intervals)
    range_years: Optional[float] = None
    if merged:
        total_months = sum((end - start + 1) for start, end in merged)
        range_years = round(total_months / 12.0, 1)

    explicit_years = max(explicit_values) if explicit_values else None

    if range_years is not None and explicit_years is not None:
        chosen = round(max(range_years, explicit_years), 1)
        return (
            chosen,
            f"Estimated {chosen} years from merged work date ranges ({range_years} yrs) "
            f"and explicit experience statements ({explicit_years} yrs).",
        )
    if range_years is not None:
        return (
            range_years,
            f"Estimated {range_years} years from {len(merged)} non-overlapping work date range(s).",
        )
    if explicit_years is not None:
        return (
            round(explicit_years, 1),
            f"Extracted {round(explicit_years, 1)} years from explicit experience statement.",
        )

    return (
        None,
        "Years of experience could not be reliably determined from explicit statements or work history date ranges.",
    )


# ---------------------------------------------------------------------------
# 4. Contact info extraction (NEVER used in scoring)
# ---------------------------------------------------------------------------
_NON_NAME_HEADERS: frozenset[str] = frozenset(
    {
        "cv", "resume", "curriculum vitae", "profile", "summary", "experience",
        "education", "skills", "contact", "السيره الذاتيه", "ملخص", "الخبرات",
    }
)


def extract_candidate_info(text: str) -> CandidateInfo:
    """Best-effort extraction of candidate contact fields (identification only)."""
    email_match = re.search(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}", text)
    email = email_match.group(0) if email_match else None

    norm_digits = text.translate(_ARABIC_DIGITS_MAP)
    phone: Optional[str] = None
    for match in re.finditer(r"(?:\+?\d[\d\s\-().]{7,18}\d)", norm_digits):
        candidate_phone = re.sub(r"\s+", " ", match.group(0)).strip()
        digits_only = re.sub(r"\D", "", candidate_phone)
        if 8 <= len(digits_only) <= 15:
            phone = candidate_phone
            break

    name: Optional[str] = None
    explicit_name = re.search(
        r"^(?:name|full\s+name|الاسم)\s*[:\-]\s*(.+)$",
        text,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    if explicit_name:
        cand = explicit_name.group(1).strip()
        if 2 <= len(cand) <= 80:
            name = cand

    if name is None:
        for line in text.splitlines()[:8]:
            stripped = line.strip()
            if not stripped or len(stripped) > 60:
                continue
            if "@" in stripped or "http" in stripped.lower():
                continue
            if re.search(r"\d{4,}", stripped):
                continue
            if normalize_text(stripped).casefold() in _NON_NAME_HEADERS:
                continue
            words = stripped.split()
            if 1 <= len(words) <= 5:
                name = stripped
                break

    return CandidateInfo(name=name, email=email, phone=phone)


# ---------------------------------------------------------------------------
# 5. Explainable scoring & role relevance
# ---------------------------------------------------------------------------
def _tokenize_keywords(text: str) -> set[str]:
    norm = normalize_text(text).casefold()
    tokens = re.findall(r"[a-z0-9\u0621-\u064a\u0660-\u0669\u0671-\u06d3+#.]{2,}", norm)
    cleaned = {tok.strip(".") for tok in tokens}
    return {tok for tok in cleaned if len(tok) >= 2 and tok not in _STOPWORDS and not tok.isdigit()}


def calculate_role_relevance(cv_text: str, job_description: JobDescriptionInput) -> tuple[float, str]:
    """Compute documented keyword overlap between CV text and job title/description."""
    jd_keywords = _tokenize_keywords(f"{job_description.title} {job_description.description}")
    if not jd_keywords:
        return 100.0, "No distinct keywords in job title/description; treated as full match."

    cv_tokens = _tokenize_keywords(cv_text)
    matched = sorted(jd_keywords & cv_tokens)
    score = round((len(matched) / len(jd_keywords)) * 100.0, 2)
    return (
        score,
        f"Matched {len(matched)} of {len(jd_keywords)} job-description keywords ({score:.1f}%).",
    )


def calculate_match_score(
    cv_text: str,
    job_description: JobDescriptionInput,
    scoring_config: ScoringConfig,
    matched_required: list[str],
    missing_required: list[str],
    matched_nice: list[str],
    relevant_experience_years: Optional[float],
    experience_reason: str,
) -> tuple[float, ScoreBreakdown]:
    """Calculate transparent 0-100 match score and per-criterion breakdown.

    Any criterion with status ``unknown`` (such as undetermined experience)
    or ``not_applicable`` (such as empty nice-to-have skills or 0 weight)
    is NOT scored as 0; its weight is excluded from the denominator and the
    remaining evaluated criteria are scaled proportionally to 100%.
    """
    req_total = len(job_description.required_skills)
    req_raw = round((len(matched_required) / req_total) * 100.0, 2) if req_total else 100.0
    req_expl = (
        f"Matched {len(matched_required)} of {req_total} required skills ({req_raw:.1f}%)."
    )

    # Experience criterion
    if scoring_config.experience_weight == 0:
        exp_status: Literal["evaluated", "unknown", "not_applicable"] = "not_applicable"
        exp_raw: Optional[float] = None
        exp_expl = "Experience weight was set to 0 by scoring_config."
    elif relevant_experience_years is None:
        exp_status = "unknown"
        exp_raw = None
        exp_expl = (
            f"{experience_reason} Marked as 'unknown' (not scored as 0) and excluded from "
            f"the score denominator; remaining evaluated criteria were scaled proportionally."
        )
    elif job_description.min_years_experience == 0:
        exp_status = "evaluated"
        exp_raw = 100.0
        exp_expl = (
            f"Candidate has ~{relevant_experience_years} years of experience "
            f"(minimum required: 0 years -> 100.0%)."
        )
    else:
        exp_status = "evaluated"
        exp_raw = round(
            min(100.0, (relevant_experience_years / job_description.min_years_experience) * 100.0),
            2,
        )
        exp_expl = (
            f"Candidate has ~{relevant_experience_years} years vs. "
            f"{job_description.min_years_experience} required ({exp_raw:.1f}%)."
        )

    # Nice-to-have skills criterion
    nth_total = len(job_description.nice_to_have_skills)
    if scoring_config.nice_to_have_skills_weight == 0:
        nth_status: Literal["evaluated", "unknown", "not_applicable"] = "not_applicable"
        nth_raw: Optional[float] = None
        nth_expl = "Nice-to-have weight was set to 0 by scoring_config."
    elif nth_total == 0:
        nth_status = "not_applicable"
        nth_raw = None
        nth_expl = (
            "No nice-to-have skills specified in job description; excluded from denominator "
            "and remaining criteria scaled proportionally."
        )
    else:
        nth_status = "evaluated"
        nth_raw = round((len(matched_nice) / nth_total) * 100.0, 2)
        nth_expl = (
            f"Matched {len(matched_nice)} of {nth_total} nice-to-have skills ({nth_raw:.1f}%)."
        )

    # Role relevance criterion (simple keyword overlap)
    if scoring_config.role_relevance_weight == 0:
        rel_status: Literal["evaluated", "unknown", "not_applicable"] = "not_applicable"
        rel_raw: Optional[float] = None
        rel_expl = "Role relevance weight was set to 0 by scoring_config."
    else:
        rel_status = "evaluated"
        rel_raw, rel_expl = calculate_role_relevance(cv_text, job_description)

    # Compute proportional scaling over evaluated weights
    criteria_specs: list[
        tuple[str, Literal["evaluated", "unknown", "not_applicable"], Optional[float], float, str]
    ] = [
        ("required_skills", "evaluated", req_raw, scoring_config.required_skills_weight, req_expl),
        ("experience", exp_status, exp_raw, scoring_config.experience_weight, exp_expl),
        ("nice_to_have_skills", nth_status, nth_raw, scoring_config.nice_to_have_skills_weight, nth_expl),
        ("role_relevance", rel_status, rel_raw, scoring_config.role_relevance_weight, rel_expl),
    ]

    evaluated_weight = sum(
        weight for _, status, raw, weight, _ in criteria_specs if status == "evaluated" and raw is not None
    )

    built: dict[str, CriterionScore] = {}
    total_score = 0.0
    for key, status, raw, weight, expl in criteria_specs:
        if status == "evaluated" and raw is not None and evaluated_weight > 0:
            pts = round((raw * weight) / evaluated_weight, 2)
            total_score += pts
            if evaluated_weight < 99.99:
                expl = f"{expl} Effective weight scaled from {weight:.1f}% to {round((weight / evaluated_weight) * 100.0, 1)}%."
        else:
            pts = 0.0
        built[key] = CriterionScore(
            status=status,
            raw_score=raw,
            weight=weight,
            weighted_points=pts,
            explanation=expl,
        )

    final_score = round(min(100.0, max(0.0, total_score)), 2)
    return final_score, ScoreBreakdown(**built)


# ---------------------------------------------------------------------------
# 6 & 7. Recommendation & factual narrative
# ---------------------------------------------------------------------------
def build_recommendation(
    match_score: float,
    min_score_threshold: Optional[float],
) -> RecommendationDetail:
    """Map match_score to an advisory recommendation using named constants."""
    if min_score_threshold is not None:
        meets = match_score >= min_score_threshold
        if meets:
            label: Literal[
                "recommended_for_interview",
                "consider_with_reservations",
                "needs_human_review",
            ] = "recommended_for_interview"
        elif match_score >= max(0.0, min_score_threshold - THRESHOLD_CONSIDER_BAND):
            label = "consider_with_reservations"
        else:
            label = "needs_human_review"
        return RecommendationDetail(
            label=label,
            meets_threshold=meets,
            threshold_used=min_score_threshold,
            note=HUMAN_REVIEW_NOTICE,
        )

    if match_score >= DEFAULT_RECOMMEND_THRESHOLD:
        label = "recommended_for_interview"
    elif match_score >= DEFAULT_CONSIDER_THRESHOLD:
        label = "consider_with_reservations"
    else:
        label = "needs_human_review"

    return RecommendationDetail(
        label=label,
        meets_threshold=None,
        threshold_used=None,
        note=HUMAN_REVIEW_NOTICE,
    )


def build_narrative(
    job_description: JobDescriptionInput,
    matched_required: list[str],
    missing_required: list[str],
    matched_nice: list[str],
    relevant_experience_years: Optional[float],
    experience_status: str,
    match_score: float,
    recommendation: RecommendationDetail,
) -> tuple[list[str], list[str], str]:
    """Generate strengths, weaknesses, and summary strictly from verified matches/gaps."""
    strengths: list[str] = []
    weaknesses: list[str] = []

    if matched_required:
        strengths.append(
            f"Matches {len(matched_required)} of {len(job_description.required_skills)} "
            f"required skill(s): {', '.join(matched_required)}."
        )
    if matched_nice:
        strengths.append(f"Has nice-to-have skill(s): {', '.join(matched_nice)}.")
    if relevant_experience_years is not None:
        if relevant_experience_years >= job_description.min_years_experience:
            strengths.append(
                f"Estimated experience (~{relevant_experience_years} years) meets the "
                f"{job_description.min_years_experience}-year minimum."
            )
        else:
            weaknesses.append(
                f"Estimated experience (~{relevant_experience_years} years) is below the "
                f"{job_description.min_years_experience}-year minimum."
            )
    elif experience_status == "unknown":
        weaknesses.append(
            "Relevant years of experience could not be reliably determined from the CV."
        )

    if missing_required:
        weaknesses.append(
            f"Missing {len(missing_required)} required skill(s): {', '.join(missing_required)}."
        )

    if not strengths:
        strengths.append("No required or nice-to-have skills from the job description were detected.")
    if not weaknesses:
        weaknesses.append("No skill or minimum-experience gaps detected against the job description.")

    summary = (
        f"Score {match_score:.1f}/100 for {job_description.title}: "
        f"{len(matched_required)}/{len(job_description.required_skills)} required skills matched"
        + (
            f", ~{relevant_experience_years} years experience."
            if relevant_experience_years is not None
            else ", experience unknown."
        )
        + f" Advisory recommendation: {recommendation.label}."
    )
    return strengths, weaknesses, summary


AI_ADVISORY_NOTICE = (
    "AI-generated, advisory only; review before use. "
    "Score, ranking and skill matching are computed by deterministic rules."
)


def evaluate_single_cv(
    candidate_id: str,
    cv: CVDocumentInput,
    job_description: JobDescriptionInput,
    scoring_config: ScoringConfig,
    use_llm: bool = False,
) -> CandidateEvaluationReport:
    """Run the full deterministic screening pipeline for a single validated CV."""
    cv_text = extract_cv_text(cv)
    language = detect_language(cv_text)
    candidate_info = extract_candidate_info(cv_text)

    matched_req, missing_req = match_skills(cv_text, job_description.required_skills)
    matched_nth, missing_nth = match_skills(cv_text, job_description.nice_to_have_skills)
    all_job_skills = [*job_description.required_skills, *job_description.nice_to_have_skills]
    extracted_skills = extract_all_skills(cv_text, job_skills=all_job_skills)

    exp_years, exp_reason = extract_experience_years(cv_text)
    match_score, breakdown = calculate_match_score(
        cv_text=cv_text,
        job_description=job_description,
        scoring_config=scoring_config,
        matched_required=matched_req,
        missing_required=missing_req,
        matched_nice=matched_nth,
        relevant_experience_years=exp_years,
        experience_reason=exp_reason,
    )
    recommendation = build_recommendation(match_score, job_description.min_score_threshold)
    strengths, weaknesses, summary = build_narrative(
        job_description=job_description,
        matched_required=matched_req,
        missing_required=missing_req,
        matched_nice=matched_nth,
        relevant_experience_years=exp_years,
        experience_status=breakdown.experience.status,
        match_score=match_score,
        recommendation=recommendation,
    )

    label = cv.candidate_label or cv.cv_filename or candidate_id
    report = CandidateEvaluationReport(
        candidate_id=candidate_id,
        candidate_label=label,
        candidate_info=candidate_info,
        detected_language=language,
        extracted_skills=extracted_skills,
        relevant_experience_years=exp_years,
        matched_skills=matched_req,
        missing_skills=missing_req,
        nice_to_have_matched=matched_nth,
        nice_to_have_missing=missing_nth,
        match_score=match_score,
        scoring_config_used=scoring_config,
        score_breakdown=breakdown,
        recommendation=recommendation,
        strengths=strengths,
        weaknesses=weaknesses,
        summary=summary,
        kilo_gateway_used=False,
    )

    if not use_llm:
        return report

    ai = generate_ai_summary(
        cv_text=cv_text,
        language=language,
        job_title=job_description.title,
        matched_skills=matched_req,
        missing_skills=missing_req,
        candidate_names=[candidate_info.name or ""],
    )
    update = {
        "kilo_gateway_used": ai["kilo_gateway_used"],
        "llm_status": ai["llm_status"],
    }
    if ai["llm_status"] == "used":
        update["ai_summary"] = ai["ai_summary"]
        update["ai_strengths"] = ai["ai_strengths"]
        update["ai_advisory_notice"] = AI_ADVISORY_NOTICE
    return report.model_copy(update=update)


# ---------------------------------------------------------------------------
# 8. Tool registry metadata
# ---------------------------------------------------------------------------
TOOLS: list[dict[str, Any]] = [
    {
        "name": "extract_text_from_file_bytes",
        "description": "Extract plain text from PDF, DOCX, or TXT bytes with format/encoding validation.",
        "permissions": ["cv:read"],
    },
    {
        "name": "extract_candidate_info",
        "description": "Extract candidate name, email, and phone for identification only (never scored).",
        "permissions": ["cv:read"],
    },
    {
        "name": "match_skills",
        "description": "Token-aware, alias-supported skill matching against English and Arabic CV text.",
        "permissions": ["cv:read"],
    },
    {
        "name": "extract_experience_years",
        "description": "Estimate years of work experience from date ranges (merged overlaps) and statements.",
        "permissions": ["cv:read"],
    },
    {
        "name": "calculate_match_score",
        "description": "Compute explainable 0-100 match score and per-criterion breakdown from scoring_config.",
        "permissions": ["cv:score"],
    },
    {
        "name": "evaluate_single_cv",
        "description": "Run the end-to-end deterministic evaluation pipeline for one CV.",
        "permissions": ["cv:read", "cv:score"],
    },
]


def list_tools() -> list[dict[str, Any]]:
    """Return declared Agent 04 tool definitions."""
    return list(TOOLS)
    