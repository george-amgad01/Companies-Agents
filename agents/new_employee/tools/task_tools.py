# -*- coding: utf-8 -*-
"""Task tools: the onboarding checklist and the pending tasks from the previous employee."""
from tools.data_loader import load_company_data, employee_name
from tools.registry import Tool, register


def build_onboarding_checklist(up_to_day: int = 5):
    items = [c for c in load_company_data()["onboarding_checklist"] if c["day"] <= up_to_day]
    return [{"id": c["id"], "day": c["day"], "title": c["title"], "owner": employee_name(c["owner_id"]),
             "requires_human": c["requires_human"]} for c in sorted(items, key=lambda c: (c["day"], c["id"]))]


def get_handover_tasks(status: str = ""):
    d = load_company_data()
    out = []
    for t in d["handover_tasks"]:
        if status and t["status"] != status:
            continue
        out.append({"id": t["id"], "title": t["title"], "due": t["due"], "status": t["status"], "contact": employee_name(t["contact_id"]),
                    "notes": t["notes"], "project_id": t["project_id"],
                    "uncertain": t["status"] in ("Uncertain", "Not started", "On hold")})
    return out


register(Tool("build_onboarding_checklist", "Builds the onboarding checklist up to a given day with the owner of every item.",
              {"type": "object", "properties": {"up_to_day": {"type": "integer", "description": "Last day the build covers"}}}, build_onboarding_checklist))
register(Tool("get_handover_tasks", "Shows the pending tasks the previous employee left and their status.",
              {"type": "object", "properties": {"status": {"type": "string"}}}, get_handover_tasks))
