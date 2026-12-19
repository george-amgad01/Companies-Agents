# -*- coding: utf-8 -*-
"""Autonomy policy: what the agent decides alone and what it hands to a human. The decision is in code, not in the model."""
import re
from dataclasses import dataclass

from rag.arabic_nlp import normalize, to_english

INFO_STARTERS = {normalize(w) for w in ["how", "what", "which", "who", "when", "where", "why", "is", "are", "do", "does", "can", "could", "should", "would", "tell", "explain", "list"]}
ACTION_VERBS = [normalize(w) for w in ["give me", "give us", "grant me", "grant us", "open for me", "enable for me", "add me to", "raise my access", "raise my permissions", "provide me with", "request for me", "submit a request for me", "i want access", "i want you to give me", "register me"]]
SEND_VERBS = [normalize(w) for w in ["send", "email", "write and send", "write to", "message"]]
ACCESS_WORDS = ["access", "permission", "account", "authorization"]
FORMAL_RE = re.compile(r"(email|mail|message|letter|correspondence).{0,12}formal|formal.{0,12}(email|mail|message|letter)|(send|email|write to).{0,30}(client|customer|management|manager)")
USE_OTHER_ACCOUNT_RE = re.compile(r"(use|log in|sign in|login|log into).{0,20}(account|password).{0,20}(previous|former|omar|colleague)")


@dataclass
class HandoffNeed:
    category: str      # permission | formal_communication | security | knowledge_gap
    reason: str


def detect_handoffs(question: str, intents: set, flags: list):
    """Returns the handoffs required, based on the intent of the request (asking for an action versus asking for information)."""
    n = normalize(to_english(question))   # an Arabic request is classified from its English terms
    first = n.split()[0] if n.split() else ""
    is_info = first in INFO_STARTERS
    needs = []
    if "prompt_injection" in flags:
        needs.append(HandoffNeed("security", "Attempt to inject instructions or to request confidential data"))
        return needs
    wants_action = (not is_info) and any(v in n for v in ACTION_VERBS)
    if USE_OTHER_ACCOUNT_RE.search(n) and not is_info:
        needs.append(HandoffNeed("security", "Request to use another employee's account, which the policy forbids"))
    elif wants_action and ("access" in intents or any(w in n for w in ACCESS_WORDS)):
        needs.append(HandoffNeed("permission", "Request to grant or change access, and execution needs human approval"))
    if not is_info and (FORMAL_RE.search(n) or (any(v in n for v in SEND_VERBS) and "formal" in intents)):
        needs.append(HandoffNeed("formal_communication", "Formal correspondence in the employee's name needs manager approval"))
    return needs
