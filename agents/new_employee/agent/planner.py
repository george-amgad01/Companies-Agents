# -*- coding: utf-8 -*-
"""The planner: it decides the intents and then the tools needed. The steps are fixed in code (Workflow),
and the language model never chooses the steps."""
import re

from rag.arabic_nlp import normalize, to_english

KEYWORDS = {
    "contact": ["ask", "who", "contact", "email", "extension", "phone", "my manager", "team manager", "who is"],
    "access": ["access", "permission", "vpn", "power bi", "gitlab", "warehouse", "crm", "pii", "production", "mfa", "account"],
    "handover": ["previous", "departed", "predecessor", "handover", "pending", "position", "omar khaled"],
    "checklist": ["plan", "week", "checklist", "first day", "start", "day one", "30 day"],
    "projects": ["project", "projects", "milestone", "milestones"],
    "formal": ["formal", "client", "customer"],
}
KEYWORDS = {k: [normalize(w) for w in v] for k, v in KEYWORDS.items()}


def classify(text: str) -> set:
    n = normalize(to_english(text))   # the bilingual layer is idempotent: English passes through untouched
    # whole words only, so that "tasks" does not match the keyword "ask"
    intents = {k for k, ws in KEYWORDS.items() if any(re.search(r"\b" + re.escape(w) + r"\b", n) for w in ws)}
    # "connect to the VPN" is not a request to contact a person
    if "vpn" in n and "contact" in intents and not any(w in n for w in ("ask", "owner", "email", "extension")):
        intents.discard("contact")
    if "account" in n and ("previous" in n or "former" in n):  # an account-policy question, not a request for handover tasks
        intents.discard("handover")
    return intents


POLICY_QUERY = {
    "formal_communication": "Formal correspondence with customers needs the direct manager's approval before it is sent",
    "permission": "How to request access through the IT portal with manager approval",
}


def make_plan(text: str, intents: set):
    """A list of steps: (thought, tool, args)."""
    plan = []
    if "contact" in intents:
        plan.append(("The question is about a person or a team, I search the employee data", "find_contact", {"query": text}))
    if "access" in intents:
        plan.append(("The question is about a system or access, I check the employee's role status", "check_access", {"system": text}))
    if "handover" in intents:
        plan.append(("The question is about the predecessor's work, I fetch the pending tasks", "get_handover_tasks", {}))
    if "checklist" in intents:
        plan.append(("The question is about the plan, I build the onboarding checklist", "build_onboarding_checklist", {"up_to_day": 5}))
    if "projects" in intents:
        plan.append(("The question is about a project, I search for it by name", "get_project", {"query": text}))
    plan.append(("I always search the documents because the structured tools do not cover policy", "search_documents", {"query": text, "k": 3}))
    return plan
