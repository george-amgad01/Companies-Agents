# -*- coding: utf-8 -*-
"""Project tools."""
from rag.arabic_nlp import tokenize, to_english
from tools.data_loader import load_company_data, employee_name, current_user
from tools.registry import Tool, register


def _fmt(p):
    return {"id": p["id"], "name": p["name"], "status": p["status"], "lead": employee_name(p["lead_id"]),
            "stakeholder": employee_name(p["stakeholder_id"]), "next_milestone": (p["milestones"] or [{}])[0],
            "risks": p["risks"], "description": p["description"]}


def list_projects(mine_only: bool = True):
    me, d = current_user(), load_company_data()
    ps = [p for p in d["projects"] if (not mine_only) or p["team_id"] == me["team_id"] or me["id"] in p["members"]]
    return [_fmt(p) for p in ps]


def get_project(query: str):
    q = set(tokenize(to_english(query)))
    best = []
    for p in load_company_data()["projects"]:
        s = len(q & set(tokenize(p["name"] + " " + p["description"][:80])))
        if s:
            best.append((s, p))
    best.sort(key=lambda x: -x[0])
    return [_fmt(p) for _, p in best[:2]]


register(Tool("list_projects", "Shows the employee's team projects.", {"type": "object", "properties": {"mine_only": {"type": "boolean"}}}, list_projects))
register(Tool("get_project", "Searches for a project by name or description.",
              {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}, get_project))
