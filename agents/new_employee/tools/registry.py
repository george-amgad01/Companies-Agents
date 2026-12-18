# -*- coding: utf-8 -*-
"""Tool registry: every tool has a name, a description, a JSON Schema for its parameters and a side-effect type.
Parameters are validated before execution."""
import json
import time
from dataclasses import dataclass
from typing import Callable

import config

_TYPES = {"string": str, "integer": int, "boolean": bool, "array": list}


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict        # JSON Schema
    func: Callable
    side_effect: str = "read"   # read | draft | handoff


REGISTRY = {}


def register(tool: Tool):
    REGISTRY[tool.name] = tool
    return tool


def validate(tool: Tool, args: dict):
    props, req = tool.parameters.get("properties", {}), tool.parameters.get("required", [])
    for r in req:
        if r not in args:
            raise ValueError(f"Required parameter '{r}' is missing for tool {tool.name}")
    for k, v in args.items():
        if k not in props:
            raise ValueError(f"Unknown parameter '{k}' in tool {tool.name}")
        t = _TYPES.get(props[k].get("type"))
        if t and not isinstance(v, t):
            raise ValueError(f"Parameter '{k}' must be of type {props[k]['type']}")
        if "enum" in props[k] and v not in props[k]["enum"]:
            raise ValueError(f"Value '{k}' must be one of {props[k]['enum']}")


def call_tool(name: str, args: dict = None, caller: str = "onboarding-buddy"):
    """Runs a tool after validation and records the call in the action log (audit log)."""
    args = args or {}
    if name not in REGISTRY:
        raise KeyError(f"Unknown tool: {name}")
    tool = REGISTRY[name]
    validate(tool, args)
    result = tool.func(**args)
    try:
        config.RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        with open(config.ACTION_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "caller": caller, "tool": name,
                                "args": args, "side_effect": tool.side_effect}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    return result


def tool_schemas():
    """Tool schemas in a format close to Function Calling / MCP."""
    return [{"name": t.name, "description": t.description, "input_schema": t.parameters,
             "side_effect": t.side_effect} for t in REGISTRY.values()]
