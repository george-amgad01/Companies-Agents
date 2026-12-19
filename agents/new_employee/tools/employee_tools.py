# -*- coding: utf-8 -*-
"""Employee tools: the profile, who to contact, and my access by role."""
from rag.arabic_nlp import tokenize, normalize, to_english
from tools.data_loader import load_company_data, employees_by_id, current_user, employee_name
from tools.registry import Tool, register


def get_my_profile():
    d, me, E = load_company_data(), current_user(), employees_by_id()
    team = next((t for t in d["teams"] if t["id"] == me["team_id"]), {})
    pred = E.get(d["departed_predecessor_id"], {})
    buddy = next((e for e in E.values() if e["team_id"] == me["team_id"] and e["id"] not in (me["id"], me["manager_id"])
                  and e["status"] == "active" and e["role_id"] == "R-SDA"), None)
    return {"name": me["name"], "role": me["role"], "team": team.get("name"), "start_date": me.get("start_date"),
            "manager": {"name": employee_name(me["manager_id"]), "email": E[me["manager_id"]]["email"], "ext": E[me["manager_id"]]["ext"]},
            "previous_owner": {"name": pred.get("name"), "left_date": pred.get("left_date")},
            "buddy": {"name": buddy["name"], "email": buddy["email"]} if buddy else None}


def find_contact(query: str):
    """Finds the most suitable person for a topic. Returns up to 3 results with the reason for the choice."""
    me, E = current_user(), employees_by_id()
    query = to_english(query)   # Arabic -> English terms (idempotent for English)
    nq = normalize(query)
    if any(w in nq for w in ("my manager", "my team", "direct manager", "team manager")):
        m = E[me["manager_id"]]
        return [{"name": m["name"], "role": m["role"], "email": m["email"], "ext": m["ext"], "reason": "Your direct manager"}]
    generic = set(tokenize("owner manager employee person project"))
    q = set(tokenize(query))
    out = []
    for e in E.values():
        if e["status"] != "active" or e["id"] in (me["id"], "E-00"):
            continue
        name_t, topic_t, role_t = set(tokenize(e["name"])), set(tokenize(e["topics"])), set(tokenize(e["role"]))
        s = 3 * len(q & name_t) + 2 * len(q & topic_t) + len((q - generic) & role_t)
        if s:
            why = sorted(q & (topic_t | name_t | role_t))
            out.append((s, {"name": e["name"], "role": e["role"], "email": e["email"], "ext": e["ext"],
                            "reason": "Related to: " + ", ".join(why)}))
    out.sort(key=lambda x: -x[0])
    return [o[1] for o in out[:3]]


def check_access(system: str = ""):
    """Access status of the current user's role to one system (or to every system when none is named)."""
    d, me = load_company_data(), current_user()
    role = next(r for r in d["roles"] if r["id"] == me["role_id"])
    labels = d["access_level_labels"]
    nq = normalize(to_english(system))
    rows = []
    for s in d["systems"]:
        lvl = role["access"].get(s["id"])
        match = any(normalize(a) in nq for a in s["aliases"]) or normalize(s["name"]) in nq
        rows.append({"system_id": s["id"], "system": s["name"], "level": lvl, "label": labels[lvl],
                     "owner": employee_name(s["owner_id"]), "matched": bool(system) and match})
    if system:
        hit = [r for r in rows if r["matched"]]
        return hit
    return rows


register(Tool("get_my_profile", "Shows the current employee's profile: role, team, manager and predecessor.",
              {"type": "object", "properties": {}}, get_my_profile))
register(Tool("find_contact", "Finds the most suitable person to contact about a topic.",
              {"type": "object", "properties": {"query": {"type": "string", "description": "The topic, role or name"}}, "required": ["query"]}, find_contact))
register(Tool("check_access", "Shows the access status of the employee's role on one system (it grants nothing).",
              {"type": "object", "properties": {"system": {"type": "string", "description": "System name or one of its aliases"}}}, check_access))
