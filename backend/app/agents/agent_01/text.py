"""Text utilities used by the Email Agent's analysis.

Deliberately dependency-free: sentence splitting, boilerplate removal, a
frequency-based extractive summary and light language detection for English
and Arabic.
"""

from __future__ import annotations

import math
import re
from typing import Iterable

ARABIC_CHAR = re.compile(r"[\u0600-\u06FF]")
LATIN_CHAR = re.compile(r"[A-Za-z]")
WORD = re.compile(r"[A-Za-z\u0600-\u06FF]{2,}")
SENTENCE_SPLIT = re.compile(r"(?<=[.!?؟])\s+|\n+")

QUOTE_HEADERS = (
    re.compile(r"^-{2,}\s*original message\s*-{2,}$", re.IGNORECASE),
    re.compile(r"^on .{0,160}wrote:$", re.IGNORECASE),
    re.compile(r"^from:\s.+$", re.IGNORECASE),
    re.compile(r"^_{5,}$"),
    re.compile(r"^-{4,}$"),
)

SIGNATURE_MARKERS = (
    "-- ",
    "sent from my",
    "best regards",
    "kind regards",
    "regards,",
    "thanks,",
    "thank you,",
    "شكرا",
    "مع تحياتي",
    "تحياتي",
)

STOPWORDS = {
    "the", "and", "for", "you", "your", "with", "that", "this", "from", "have",
    "has", "are", "was", "were", "will", "would", "can", "could", "should",
    "our", "their", "them", "they", "there", "here", "about", "into", "than",
    "then", "when", "what", "which", "who", "how", "all", "any", "not", "but",
    "out", "get", "got", "please", "kindly", "dear", "hi", "hello", "regards",
    "we", "us", "it", "its", "is", "be", "been", "being", "do", "does", "did",
    "of", "to", "in", "on", "at", "as", "by", "or", "if", "so", "up", "no",
    "في", "من", "على", "إلى", "الى", "عن", "مع", "هذا", "هذه", "ذلك", "التي",
    "الذي", "أن", "ان", "كان", "كانت", "هو", "هي", "و", "ثم", "قد", "كل",
    "بعد", "قبل", "برجاء", "من فضلك", "شكرا",
}


def normalize_whitespace(text: str) -> str:
    return re.sub(r"[ \t]+", " ", (text or "").replace("\r\n", "\n")).strip()


def detect_language(text: str) -> str:
    """Return ``ar``, ``en`` or ``mixed`` from the script ratio."""
    arabic = len(ARABIC_CHAR.findall(text or ""))
    latin = len(LATIN_CHAR.findall(text or ""))
    if arabic == 0 and latin == 0:
        return "en"
    if arabic and latin:
        ratio = arabic / (arabic + latin)
        if ratio >= 0.6:
            return "ar"
        if ratio <= 0.1:
            return "en"
        return "mixed"
    return "ar" if arabic else "en"


def clean_body(body: str) -> str:
    """Remove quoted history, signature blocks and excess blank lines."""
    lines = normalize_whitespace(body).split("\n")
    kept: list[str] = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if any(pattern.match(stripped) for pattern in QUOTE_HEADERS):
            break
        if stripped.startswith(">"):
            continue
        lowered = stripped.lower()
        if index > len(lines) * 0.5 and any(marker in lowered for marker in SIGNATURE_MARKERS):
            break
        kept.append(line)
    cleaned = "\n".join(kept)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def split_sentences(text: str) -> list[str]:
    sentences: list[str] = []
    for chunk in SENTENCE_SPLIT.split(text or ""):
        candidate = chunk.strip(" \t-•*")
        if len(candidate) >= 3:
            sentences.append(candidate)
    return sentences


def tokenize(text: str) -> list[str]:
    return [w.lower() for w in WORD.findall(text or "")]


def _term_frequencies(sentences: Iterable[str]) -> dict[str, float]:
    counts: dict[str, float] = {}
    for sentence in sentences:
        for token in tokenize(sentence):
            if token in STOPWORDS or len(token) < 3:
                continue
            counts[token] = counts.get(token, 0.0) + 1.0
    return counts


HINT_WORDS = (
    "deadline", "due", "by", "before", "submit", "send", "review", "approve",
    "confirm", "sign", "action", "required", "urgent", "please", "attach",
    "meeting", "invoice", "payment", "bug", "outage", "error", "failure",
    "بحلول", "قبل", "مطلوب", "أرسل", "من فضلك", "برجاء", "موعد", "تسليم",
)


def score_sentences(sentences: list[str]) -> list[tuple[int, str, float]]:
    """Score each sentence by keyword density, position and hint words."""
    frequencies = _term_frequencies(sentences)
    max_frequency = max(frequencies.values(), default=1.0)
    scored: list[tuple[int, str, float]] = []
    for index, sentence in enumerate(sentences):
        tokens = [t for t in tokenize(sentence) if t not in STOPWORDS and len(t) >= 3]
        density = sum(frequencies.get(t, 0.0) for t in tokens) / max_frequency
        length_penalty = math.sqrt(max(len(tokens), 1))
        position_bonus = 0.8 if index == 0 else (0.4 if index == 1 else 0.0)
        hint_bonus = 0.7 if any(h in sentence.lower() for h in HINT_WORDS) else 0.0
        score = density / length_penalty + position_bonus + hint_bonus
        scored.append((index, sentence, score))
    return scored


def extractive_summary(
    sentences: list[str], max_sentences: int = 2, max_chars: int = 320
) -> str:
    """Build a summary from the highest scoring sentences, in original order."""
    if not sentences:
        return ""
    if len(sentences) == 1:
        return truncate(sentences[0], max_chars)
    ranked = sorted(score_sentences(sentences), key=lambda item: item[2], reverse=True)
    chosen = sorted(ranked[:max_sentences], key=lambda item: item[0])
    summary = " ".join(sentence for _, sentence, _ in chosen)
    return truncate(summary, max_chars)


def key_points_from(
    sentences: list[str], exclude: str = "", max_points: int = 4
) -> list[str]:
    """Return the strongest remaining sentences as bullet points."""
    if not sentences:
        return []
    points: list[str] = []
    excluded = normalize_whitespace(exclude)
    for _, sentence, _ in sorted(
        score_sentences(sentences), key=lambda item: item[2], reverse=True
    ):
        candidate = normalize_whitespace(sentence)
        if not candidate or candidate in excluded:
            continue
        if any(candidate in existing or existing in candidate for existing in points):
            continue
        points.append(truncate(candidate, 220))
        if len(points) >= max_points:
            break
    return points


def truncate(text: str, limit: int) -> str:
    text = normalize_whitespace(text)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    boundary = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "), cut.rfind("؟ "))
    if boundary >= limit * 0.5:
        return cut[: boundary + 1].strip()
    return cut.rsplit(" ", 1)[0].strip() + "..."
