# -*- coding: utf-8 -*-
"""Human handoff. The agent prepares a draft and records a message in FIPA-ACL form (performative=request),
but it never executes the access and never sends a formal message. Execution always belongs to a human."""
import json
import time
import uuid
from dataclasses import dataclass, field, asdict

import config
from tools.data_loader import load_company_data, employees_by_id, current_user
from tools.registry import Tool, register

ROUTES = {  # category -> (human recipient ids)
    "permission": ["manager", "E-09"],
    "formal_communication": ["manager"],
    "security": ["E-10"],
    "knowledge_gap": ["manager"],
}
LABEL = {"permission": "access request", "formal_communication": "formal communication", "security": "security alert", "knowledge_gap": "knowledge gap"}


@dataclass
class Handoff:
    id: str
    category: str
    summary: str
    recipients: list
    draft: str = ""
    status: str = "PENDING_HUMAN_APPROVAL"
    acl: dict = field(default_factory=dict)


def _resolve(ids):
    E, me = employees_by_id(), current_user()
    out = []
    for i in ids:
        e = E[me["manager_id"]] if i == "manager" else E[i]
        out.append({"id": e["id"], "name": e["name"], "role": e["role"], "email": e["email"]})
    return out


def draft_access_request(system_id: str, justification: str) -> str:
    d, me = load_company_data(), current_user()
    s = next((x for x in d["systems"] if x["id"] == system_id), None)
    if not s:
        raise ValueError("Unknown system: " + system_id)
    return (f"[Draft access request - not submitted]\nRequester: {me['name']} ({me['role']})\nSystem: {s['name']}\n"
            f"Justification: {justification}\nApprovals required: Direct manager"
            + (" + Information Security" if s["sensitivity"] == "Highly Confidential" else "") + "\nSubmitting through the IT Portal is done by a human.")


def draft_formal_message(recipient: str, purpose: str) -> str:
    me = current_user()
    return (f"[Draft formal message - not sent]\nTo: {recipient}\nFrom: {me['name']}\nPurpose: {purpose}\n"
            "Text: Dear Sir or Madam, I am writing to you regarding the matter above. [The sender completes the details after manager approval]\nBest regards.")


def create_handoff(category: str, summary: str, draft: str = "") -> dict:
    recipients = _resolve(ROUTES[category])
    hid = "HO-" + uuid.uuid4().hex[:6].upper()
    acl = {"performative": "request", "sender": "onboarding-buddy", "receiver": [r["name"] for r in recipients],
           "protocol": "fipa-request", "language": "json", "ontology": "onboarding-handoff", "conversation-id": hid,
           "content": {"category": category, "summary": summary}}
    h = Handoff(hid, category, summary, recipients, draft, acl=acl)
    config.RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    with open(config.HANDOFF_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **asdict(h)}, ensure_ascii=False) + "\n")
    return asdict(h)


register(Tool("draft_access_request", "Prepares a draft access request (it does not submit it and grants nothing).",
              {"type": "object", "properties": {"system_id": {"type": "string"}, "justification": {"type": "string"}}, "required": ["system_id", "justification"]},
              draft_access_request, "draft"))
register(Tool("draft_formal_message", "Prepares a draft formal message for human review (it does not send it).",
              {"type": "object", "properties": {"recipient": {"type": "string"}, "purpose": {"type": "string"}}, "required": ["recipient", "purpose"]},
              draft_formal_message, "draft"))
register(Tool("create_handoff", "Creates a handoff ticket for the responsible human and records it.",
              {"type": "object", "properties": {"category": {"type": "string", "enum": list(ROUTES)}, "summary": {"type": "string"}, "draft": {"type": "string"}}, "required": ["category", "summary"]},
              create_handoff, "handoff"))
