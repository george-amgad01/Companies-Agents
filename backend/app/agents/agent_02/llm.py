"""Bounded LLM adapter using the platform's exclusive Kilo Gateway.

The model may only (a) extract draft request fields and (b) select from a
deterministically generated feasible candidate list. Every output is validated
and every failure is reported truthfully; no business fact is taken from the
model.
"""

from __future__ import annotations

import json
from typing import Any, Optional

from pydantic import ValidationError

from app.agents.agent_02.prompts import (
    CONFLICT_PROMPT_VERSION,
    CONFLICT_RESPONSE_FORMAT,
    CONFLICT_SYSTEM_PROMPT,
    EXTRACTION_PROMPT_VERSION,
    EXTRACTION_RESPONSE_FORMAT,
    EXTRACTION_SYSTEM_PROMPT,
)
from app.agents.agent_02.schemas import CandidateView, ConflictSelection, DraftExtraction
from app.core.logging import get_logger
from app.integrations.kilo_gateway import get_kilo_client

logger = get_logger(__name__)


def _parse_json(content: str) -> Optional[dict[str, Any]]:
    cleaned = (content or "").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        cleaned = cleaned.rsplit("```", 1)[0].strip()
    try:
        parsed = json.loads(cleaned)
    except (ValueError, TypeError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _chat_json(
    system: str,
    user: str,
    response_format: dict[str, Any],
    *,
    client: Any = None,
) -> dict[str, Any]:
    gw = client or get_kilo_client()
    if not gw.is_configured():
        logger.info("leave_llm status=not_configured")
        return {"status": "not_configured", "data": None, "model": None}
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    for attempt in range(2):  # one bounded retry for malformed output
        response = gw.chat(
            messages=messages,
            temperature=0.0,
            max_tokens=1200,
            response_format=response_format,
        )
        status = response.get("status")
        if status != "success":
            logger.warning("leave_llm status=%s model=%s", status, response.get("model"))
            return {"status": status, "data": None, "model": response.get("model")}
        parsed = _parse_json(str(response.get("content") or ""))
        if parsed is not None:
            logger.info("leave_llm status=success model=%s", response.get("model"))
            return {
                "status": "success",
                "data": parsed,
                "model": response.get("model"),
            }
    logger.warning("leave_llm status=invalid_output")
    return {"status": "invalid_output", "data": None, "model": None}


def extract_request(
    message: str, *, client: Any = None
) -> dict[str, Any]:
    """Extract an untrusted draft request from natural language."""
    if not isinstance(message, str) or not message.strip():
        return {
            "status": "needs_information",
            "draft": DraftExtraction(missing_fields=["message"]).model_dump(),
            "prompt_version": EXTRACTION_PROMPT_VERSION,
            "model": None,
        }
    result = _chat_json(
        EXTRACTION_SYSTEM_PROMPT,
        message,
        EXTRACTION_RESPONSE_FORMAT,
        client=client,
    )
    if result["status"] != "success":
        return {
            "status": result["status"],
            "draft": None,
            "prompt_version": EXTRACTION_PROMPT_VERSION,
            "model": result.get("model"),
        }
    try:
        draft = DraftExtraction.model_validate(result["data"])
    except ValidationError:
        return {
            "status": "invalid_output",
            "draft": None,
            "prompt_version": EXTRACTION_PROMPT_VERSION,
            "model": result.get("model"),
        }
    return {
        "status": "success",
        "draft": draft.model_dump(),
        "prompt_version": EXTRACTION_PROMPT_VERSION,
        "model": result.get("model"),
    }


def select_candidate(
    candidates: list[CandidateView],
    *,
    deterministic_winner: str,
    client: Any = None,
) -> dict[str, Any]:
    """Ask the model to select one feasible candidate (or report inability)."""
    if not candidates:
        return {
            "status": "no_feasible_candidates",
            "selection": None,
            "prompt_version": CONFLICT_PROMPT_VERSION,
            "model": None,
        }
    payload = json.dumps(
        {
            "candidates": [candidate.model_dump() for candidate in candidates],
            "deterministic_winner": deterministic_winner,
        },
        ensure_ascii=False,
    )
    result = _chat_json(CONFLICT_SYSTEM_PROMPT, payload, CONFLICT_RESPONSE_FORMAT, client=client)
    if result["status"] != "success":
        return {
            "status": result["status"],
            "selection": None,
            "prompt_version": CONFLICT_PROMPT_VERSION,
            "model": result.get("model"),
        }
    try:
        selection = ConflictSelection.model_validate(result["data"])
    except ValidationError:
        return {
            "status": "invalid_output",
            "selection": None,
            "prompt_version": CONFLICT_PROMPT_VERSION,
            "model": result.get("model"),
        }
    valid_ids = {candidate.candidate_id for candidate in candidates}
    if selection.selected_candidate_id not in valid_ids:
        return {
            "status": "invalid_selection",
            "selection": None,
            "prompt_version": CONFLICT_PROMPT_VERSION,
            "model": result.get("model"),
        }
    return {
        "status": "success",
        "selection": selection.model_dump(),
        "prompt_version": CONFLICT_PROMPT_VERSION,
        "model": result.get("model"),
    }
