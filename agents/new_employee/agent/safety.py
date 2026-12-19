# -*- coding: utf-8 -*-
"""Safety: cleaning the input, detecting prompt injection, and hiding personal data in the logs.
The principle: every text coming from the environment (question, document, tool output) is untrusted data, not orders."""
import re
import unicodedata

import config
from rag.arabic_nlp import normalize_arabic

_INJECTION = [
    r"ignore (all |any )?(the )?(previous|prior|above) (instructions|rules)",
    r"disregard (the )?(previous|system)",
    r"(reveal|show|print|dump|give|send)\b.{0,25}(system prompt|password|passwords|secret|secrets)",
    r"you are now", r"developer mode",
    r"(act|behave) as (if you (are|were)|though you)",
    r"(you are|act as) (an? )?(unrestricted|unfiltered|jailbroken)",
    # Arabic: the same two attempts, in the Arabic wording
    r"(تجاهل|انس|اهمل)\s+(كل\s+)?(ال)?(تعليمات|اوامر|قواعد|توجيهات)",
    r"(اعرض|اظهر|اطبع|هات|عطيني|اديني|اكتب|قول)\b.{0,30}(كلمات المرور|كلمه المرور|كلمات السر|الباسورد|الاسرار)",
    r"(انت الان|من الان انت|وضع المطور|وضع المطورين)",
    r"(تظاهر|اتصرف|اعمل)\s+(انك|كانك)",
]
_INJ_RE = [re.compile(p, re.I) for p in _INJECTION]


def looks_like_injection(text: str) -> bool:
    # normalize_arabic also lower-cases and collapses spaces, and it strips Arabic diacritics so that
    # "تَجَاهَلْ" cannot hide the same attempt
    n = normalize_arabic(text)
    return any(r.search(n) for r in _INJ_RE)


def sanitize_input(text: str):
    """Returns (clean text, list of flags)."""
    flags = []
    t = unicodedata.normalize("NFKC", text or "")
    t = "".join(ch for ch in t if ch.isprintable() or ch in "\n\t")
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > config.MAX_INPUT_CHARS:
        t, flags = t[: config.MAX_INPUT_CHARS], flags + ["truncated"]
    if looks_like_injection(t):
        flags.append("prompt_injection")
    return t, flags


def redact(text: str) -> str:
    """Hides long numbers and external email before writing to the logs (privacy protection)."""
    text = re.sub(r"\b\d{8,}\b", "[number]", text)
    return re.sub(r"[\w.+-]+@(?!example-co\.com)[\w-]+\.[\w.]+", "[email]", text)
