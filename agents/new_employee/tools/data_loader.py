# -*- coding: utf-8 -*-
"""The single read point for company data. No tool opens the file by itself."""
import json
from contextvars import ContextVar
from functools import lru_cache

import config

_current_user_id: ContextVar[str] = ContextVar("current_user_id", default="")


@lru_cache(maxsize=1)
def load_company_data() -> dict:
    with open(config.COMPANY_DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def employees_by_id() -> dict:
    return {e["id"]: e for e in load_company_data()["employees"]}


def employee_name(emp_id: str) -> str:
    e = employees_by_id().get(emp_id)
    return e["name"] if e else "Unknown"


def set_current_user_id(user_id: str):
    """Set the active employee for the current request/context."""
    return _current_user_id.set((user_id or "").strip())


def reset_current_user_id(token) -> None:
    try:
        _current_user_id.reset(token)
    except Exception:
        pass


def get_current_user_id() -> str:
    uid = (_current_user_id.get() or "").strip()
    if uid:
        return uid
    return load_company_data().get("current_user_id", "")


def list_users() -> list:
    """Users that can be selected in the web UI."""
    d = load_company_data()
    default_id = d.get("current_user_id", "")
    users = []
    for e in d.get("employees", []):
        if e.get("status") != "active":
            continue
        users.append({
            "id": e["id"],
            "name": e["name"],
            "role": e.get("role", ""),
            "department": e.get("department", ""),
            "team_id": e.get("team_id", ""),
            "is_default": e["id"] == default_id,
        })
    # Keep default/new joiner first, then alphabetical.
    users.sort(key=lambda u: (0 if u["is_default"] else 1, u["name"]))
    return users


def current_user() -> dict:
    d = load_company_data()
    uid = get_current_user_id()
    E = employees_by_id()
    if uid in E:
        return E[uid]
    return E[d["current_user_id"]]
