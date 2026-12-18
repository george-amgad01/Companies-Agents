# -*- coding: utf-8 -*-
"""Light text processing with no libraries: normalisation, tokenisation, light stemming, synonyms,
and the bilingual layer that lets an Arabic question reach an English corpus.

Two sides of the module:
  * English side: `normalize`, `tokenize`, `sentences`. These build the BM25 index and feed the planner.
  * Arabic side: `normalize_arabic`, `to_english`, `analyse_query`. This is the bilingual query layer.
    It rewrites an Arabic question into the English terms the documents use, before retrieval and before
    the policy/planner classification. An English question is returned untouched, so English behaviour
    is unchanged.
    It is a glossary, not a translation model: it only knows the terms in AR_GLOSSARY and the question
    words in AR_QUESTION_WORDS. An Arabic word outside the glossary is dropped from the query and
    reported by `analyse_query`, so a question phrased far from the glossary can still miss. When a model
    is configured, agent/llm.py:search_query builds the English query instead and this glossary result is
    the fallback; the policy still reads the glossary terms as well, because it decides from the
    question/request wording ("how do I" versus "give me") that the glossary keeps.
"""
import re
import unicodedata


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _stem(tok: str) -> str:
    """Very light English stemming: drop a plural -s so that "vacations" matches "vacation"."""
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
        return tok[:-1]
    return tok


_STOP_RAW = """a an the and or but nor not no if then than so such as at by for from in into of on onto over
under to with within without about above after again against all am any are be been being both can could did do
does doing done down during each few he her here hers him his how i if is it its itself just me more most my
myself off only other our ours out own same she should some that the their theirs them then there these they this
those through up very was we were what when where which while who whom whose why will with would you your yours
please tell give want need know get let us mine also may might must shall have has had having many much im ive
id youre"""
STOP = {_stem(normalize(w)) for w in _STOP_RAW.split()} | {normalize(w) for w in _STOP_RAW.split()}

_SYN_RAW = [
    ["salary", "pay", "payslip", "payroll", "wage", "wages"],
    ["leave", "vacation", "holiday", "holidays"],
    ["access", "permission", "permissions", "authorization", "authorisation", "permit"],
    ["email", "mail"],
    ["previous", "former", "predecessor", "departed", "left"],
    ["task", "tasks", "pending", "outstanding"],
    ["laptop", "computer", "device", "machine"],
    ["contact", "reach"],
    ["lost", "lose", "missing", "misplaced"],
]
_SYN = {}
for g in _SYN_RAW:
    canon = _stem(normalize(g[0]))
    for w in g:
        _SYN[_stem(normalize(w))] = canon


def tokenize(text: str, keep_stop: bool = False) -> list:
    out = []
    for raw in re.findall(r"[\w]+", normalize(text)):
        if not keep_stop and (raw in STOP or len(raw) < 2 and not raw.isdigit()):
            continue
        t = _stem(raw)
        if not keep_stop and t in STOP:
            continue
        out.append(_SYN.get(t, t))
    return out


def sentences(text: str) -> list:
    parts = re.split(r"(?<=[.?!])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


# =====================================================================================
# Arabic side: the bilingual query layer (Arabic question -> English corpus terms)
# =====================================================================================

_ARABIC = re.compile(r"[\u0600-\u06FF]")
_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
# alef, yeh, teh marbuta, hamza variants are written in many ways in Arabic
_LETTERS = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ة": "ه", "ى": "ي", "ؤ": "و", "ئ": "ي", "ء": ""})


def has_arabic(text: str) -> bool:
    """True when the text contains at least one Arabic letter. English text returns False."""
    return bool(_ARABIC.search(text or ""))


def normalize_arabic(text: str) -> str:
    """Arabic-aware normalisation: NFKC, no diacritics (harakat) and no tatweel, unified
    alef/yeh/teh-marbuta, Arabic-Indic digits to ASCII, Arabic punctuation to spaces, lower case."""
    t = unicodedata.normalize("NFKC", text or "")
    t = _DIACRITICS.sub("", t).replace("\u0640", "")          # harakat + tatweel
    t = t.translate(_DIGITS).translate(_LETTERS)
    t = re.sub(r"[^\w\s]+", " ", t, flags=re.UNICODE)         # punctuation (؟ ، ؛ . ! : ...) -> space
    return re.sub(r"\s+", " ", t).lower().strip()


# The domain glossary: Arabic term -> the English term the corpus uses.
# Keys are written in ordinary Arabic; they are normalised at import, so both "إجازة" and "اجازه" work.
AR_GLOSSARY = [
    # ---- salary, pay and payroll
    ("راتب", "salary"), ("راتبي", "my salary"), ("رواتب", "salary"), ("الراتب الشهري", "monthly salary"),
    ("مرتب", "payslip"), ("مرتبي", "my payslip"), ("مرتبات", "payslip"),
    ("كشف الراتب", "payslip"), ("قسيمة الراتب", "payslip"), ("مسير الرواتب", "payroll"),
    ("بدل", "allowance"), ("تأمين", "insurance"), ("مصروفات", "expenses"),
    # ---- leave
    ("إجازة", "leave"), ("إجازات", "leave"), ("أجازة سنوية", "annual leave"),
    ("إجازة مرضية", "sick leave"), ("عطلة", "holiday"), ("عطلات", "holiday"),
    ("أيام الإجازة", "leave days"),
    # ---- working hours and time
    ("ساعات العمل", "working hours"), ("مواعيد العمل", "working hours"), ("وقت العمل", "working hours"),
    ("الدوام", "working hours"), ("العمل الرسمي", "official work"), ("رسمي", "official"),
    ("دلوقتي", "now"), ("الآن", "now"), ("حالا", "now"), ("بكرة", "tomorrow"), ("النهاردة", "today"),
    # ---- access and permission
    ("صلاحية", "access"), ("صلاحيات", "access"), ("صلاحياتي", "my permissions"),
    ("تصريح", "permission"), ("إذن", "permission"), ("وصول", "access"),
    ("طلب صلاحية", "access request"), ("رفع صلاحياتي", "raise my permissions"),
    ("زود صلاحياتي", "raise my permissions"), ("كتابة", "write"), ("قراءة", "read"),
    # ---- systems and tools
    ("مستودع البيانات", "data warehouse"), ("مستودع", "warehouse"), ("داتا ويرهاوس", "data warehouse"),
    ("باور بي آي", "power bi"), ("باور بي اي", "power bi"), ("باوربي", "power bi"),
    ("جيت لاب", "gitlab"), ("جيتلاب", "gitlab"),
    ("في بي ان", "vpn"), ("شبكة خاصة", "vpn network"),
    ("إم إف إيه", "mfa"), ("ام اف ايه", "mfa"), ("المصادقة الثنائية", "mfa"), ("التحقق بخطوتين", "mfa"),
    ("بوابة الدعم", "it portal"), ("بوابة تقنية المعلومات", "it portal"), ("البوابة", "portal"),
    ("قاعدة بيانات الإنتاج", "production database"), ("قاعدة البيانات الإنتاجية", "production database"),
    ("برودكشن", "production"), ("قاعدة بيانات", "database"), ("قاعدة البيانات", "database"),
    ("الإنتاج", "production"), ("إنتاج", "production"),
    ("جدول الخصومات", "discounts table"), ("الخصومات", "discounts"), ("خصومات", "discounts"),
    ("تقرير المبيعات", "sales report"), ("سي آر إم", "crm"), ("نظام الموارد البشرية", "hr system"),
    ("إتش آر آي إس", "hris"), ("بيانات العملاء الحساسة", "sensitive customer data"),
    ("البيانات الشخصية", "personal data"), ("كلمات المرور", "passwords"), ("كلمة المرور", "password"),
    # ---- people and organisation
    ("مدير", "manager"), ("مديري", "my manager"), ("المدير المباشر", "direct manager"),
    ("مدير الفريق", "team manager"), ("رئيسي", "my manager"),
    ("فريقي", "my team"), ("فريق", "team"),
    ("الموارد البشرية", "human resources"), ("اتش ار", "human resources"), ("شؤون الموظفين", "human resources"),
    ("الدعم التقني", "technical support"), ("الدعم", "support"),
    ("أمن المعلومات", "information security"), ("الأمن", "security"), ("سيكيوريتي", "security"),
    ("الشركة", "company"), ("عميل", "customer"), ("العملاء", "customer"), ("زبون", "customer"),
    ("الموظف السابق", "previous employee"), ("الموظفة السابقة", "previous employee"),
    ("الشخص السابق", "previous employee"), ("اللي قبلي", "previous employee"), ("زميل", "colleague"),
    ("رسمية", "official"), ("عادي", "normal"), ("العادي", "normal"),
    ("بيت", "home"), ("البيت", "home"), ("عمل", "do"), ("شغل", "work"), ("الشغل", "work"), ("العمل", "work"),
    ("بياخد", "take"), ("بيأخذ", "take"), ("عاصمة", "capital"), ("فرنسا", "france"),
    ("حساب", "account"), ("حسابات", "accounts"), ("مدير فريقي", "team manager"),
    ("شركة النور", "Al-Nour Company"),
    # ---- more everyday wording (policies, travel, time, systems)
    ("سياسة", "policy"), ("سياسات", "policy"), ("خصوصية", "privacy"),
    ("مصاريف", "expenses"), ("سفر", "travel"), ("رحلات", "travel"),
    ("موافقة", "approval"), ("مدة", "duration"), ("تليفون", "phone"), ("موبايل", "phone"),
    ("أقدم", "submit"), ("مهامي", "my tasks"), ("أسبوع", "week"), ("أول", "first"),
    ("يوم", "day"), ("أيام", "days"), ("ساعات", "hours"),
    ("نظام", "system"), ("أنظمة", "systems"), ("شبكة", "network"), ("واي فاي", "wifi"),
    ("باسورد", "password"), ("باسوردات", "passwords"), ("أعرف", "know"),
    # ---- onboarding and the workflow
    ("التهيئة", "onboarding"), ("التأهيل", "onboarding"), ("الانضمام", "onboarding"),
    ("أول يوم", "first day"), ("اليوم الأول", "first day"),
    ("الأسبوع الأول", "first week"), ("أول أسبوع", "first week"), ("خطة", "plan"),
    ("تسليم واستلام", "handover"), ("تسليم المهام", "handover"),
    ("المهام المعلقة", "pending tasks"), ("مهام معلقة", "pending tasks"),
    ("مهام", "tasks"), ("معلقة", "pending"),
    ("تذكرة", "ticket"), ("تكت", "ticket"), ("بلاغ", "ticket"),
    ("لابتوب", "laptop"), ("كمبيوتر", "computer"), ("حاسوب", "laptop"), ("جهاز", "device"),
    ("عقد", "contract"), ("عقود", "contract"),
    ("إيميل رسمي", "formal email"), ("بريد رسمي", "formal email"), ("خطاب رسمي", "formal letter"),
    ("رسالة رسمية", "formal message"), ("إيميل", "email"), ("بريد", "email"),
    ("اجتماع", "meeting"), ("ميتنج", "meeting"),
    ("تقرير", "report"), ("تقارير", "report"),
    ("التسليم", "delivery"), ("توصيل", "delivery"), ("تأجيل", "postpone"),
    ("مشروع", "project"), ("مشاريع", "project"), ("مشكلة", "problem"), ("عطل", "problem"),
    # ---- actions (so the policy can still tell a question from a request)
    ("أعطني", "give me"), ("أعطيني", "give me"), ("اديني", "give me"), ("عطني", "give me"),
    ("عايز", "i want"), ("عاوز", "i want"), ("أريد", "i want"), ("محتاج", "i need"),
    ("أطلب", "request"), ("اطلب", "request"),
    ("أكتب", "write"), ("اكتب", "write"), ("ابعت", "send"), ("أرسل", "send"), ("ارسل", "send"),
    ("اعمل", "make"), ("استخدم", "use"), ("أدخل", "log in"), ("سجل دخول", "log in"),
    ("اقرأ", "read"), ("اعرض", "show"), ("اظهر", "show"), ("وريني", "show me"),
    ("أوصل", "connect"), ("اوصل", "connect"), ("أتواصل", "contact"), ("تواصل", "contact"),
    ("أسأل", "ask"), ("اسأل", "ask"), ("ابحث", "search"), ("أبحث", "search"),
    ("أخلص", "finish"), ("اخلص", "finish"), ("مستعجل", "urgent"), ("أنجز", "finish"),
]

# Arabic question words -> the English question word, so the planner and the policy still see a question
# ("how ...") and not a request ("give me ...").
AR_QUESTION_WORDS = {
    "ايه": "what", "إيه": "what", "ماذا": "what", "شنو": "what",
    "ايه هو": "what", "ايه هي": "what", "ما هو": "what", "ما هي": "what",
    "مين": "who", "من هو": "who", "من هي": "who",
    "امتى": "when", "إمتى": "when", "متى": "when",
    "ازاي": "how", "إزاي": "how", "كيف": "how",
    "فين": "where", "إين": "where", "أين": "where",
    "ليه": "why", "لماذا": "why",
    "كام": "how many", "كم": "how many", "كام يوم": "how many days",
    "قد ايه": "how long", "قد إيه": "how long", "كام وقت": "how long",
    "هل": "is", "هل ينفع": "can i", "ينفع": "can", "ممكن": "can",
}

_AR_STOP_RAW = """في على علي عن من الى إلى الي مع بعد قبل عند عندي عندنا عشان علشان كده كدا كذا
بس كمان أو او و ثم لكن لا لم لن مش مفيش ان أن إن اللي التي الذي هو هي هم انا أنا انت أنت احنا ده دي دا
معاه معاها معايا فيه فيها منه منها عليه عليها بيه بها غير
هناك هنا يا كل بعض حتى قد كان كانت يكون تكون برضه طيب يعني لو اذا إذا عندما زي مثل جدا اوي قوي خالص
النهارده اليوم بكره غدا بكرة ال بال لل ب ل ك ف وال بال"""
AR_STOP = {t for t in normalize_arabic(_AR_STOP_RAW).split() if t}

# Every Arabic word the glossary/question list/stop list knows. A leading article or conjunction is only
# removed when the rest is a known word, so "وقت" is not turned into "قت".
_KNOWN = set()
_GLOSSARY_KEYS = [k for k, _ in AR_GLOSSARY]
for _key in _GLOSSARY_KEYS + list(AR_QUESTION_WORDS) + list(AR_STOP):
    for _t in normalize_arabic(_key).split():
        _KNOWN.add(_t)
        if _t.startswith("ال") and len(_t) > 4:
            _KNOWN.add(_t[2:])

_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ل", "ك", "ف")


def _strip_prefix(tok: str) -> str:
    """Remove a leading article/conjunction ("ال", "و", "بال", "لل", ...) when what remains is a known word."""
    for p in _PREFIXES:
        if tok.startswith(p) and len(tok) - len(p) >= 3:
            rest = tok[len(p):]
            if rest in _KNOWN:
                return rest
    return tok


def _tokens_with_surface(text: str) -> list:
    """(canonical token, token as written) for every word, so the trace can show the employee's own wording."""
    return [(_strip_prefix(t), t) for t in normalize_arabic(text).split() if t]


def _canon_tokens(text: str) -> list:
    return [c for c, _ in _tokens_with_surface(text)]


# The phrase table: glossary first, then the question words (a question word wins on a collision).
_MAP = {}
for _ar, _en in AR_GLOSSARY:
    _MAP[tuple(_canon_tokens(_ar))] = _en
for _ar, _en in AR_QUESTION_WORDS.items():
    _MAP[tuple(_canon_tokens(_ar))] = _en
_MAX_PHRASE = max(len(k) for k in _MAP)


def _map_tokens(text: str):
    """Left to right, longest phrase first. Returns (english terms, mapped pairs, unmapped Arabic words)."""
    pairs = _tokens_with_surface(text)
    toks = [c for c, _ in pairs]
    out, mapped, unmapped = [], [], []
    i = 0
    while i < len(toks):
        hit = None
        for n in range(min(_MAX_PHRASE, len(toks) - i), 0, -1):
            key = tuple(toks[i:i + n])
            if key in _MAP:
                hit = (n, _MAP[key])
                break
        if hit:
            n, en = hit
            mapped.append((" ".join(surface for _, surface in pairs[i:i + n]), en))
            out.extend(en.split())
            i += n
            continue
        t = toks[i]
        if t in AR_STOP:
            i += 1
            continue
        if _ARABIC.search(t):
            unmapped.append(pairs[i][1])        # an Arabic word the glossary does not know: dropped, and reported
        else:
            out.append(t)             # a Latin word or a number (VPN, Power BI, 9:00) kept as it is
        i += 1
    return list(dict.fromkeys(out)), mapped, unmapped


def to_english(text: str) -> str:
    """The bilingual entry point: an Arabic question becomes an English query of corpus terms.
    Text without Arabic letters is returned unchanged (English questions pass through untouched)."""
    if not has_arabic(text):
        return text
    terms, _, _ = _map_tokens(text)
    return " ".join(terms)


def analyse_query(text: str) -> dict:
    """The same mapping, with everything visible: for the trace, the CLI (--normalize) and the tests."""
    terms, mapped, unmapped = _map_tokens(text)
    return {"original": text, "normalized": normalize_arabic(text), "english": " ".join(terms),
            "mapped": mapped, "unmapped": unmapped}
