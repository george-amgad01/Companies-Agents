"""Opt-in live Kilo Gateway smoke tests.

Run explicitly with:

    RUN_KILO_LIVE_TESTS=1 python -m pytest tests/live -q

These tests make a real network call to the configured Kilo Gateway using
the local (gitignored) environment. They never print secrets and never run
in the default suite.
"""

from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.live_kilo

WORDS = {"ok", "oke", "okay", "yes", "hi", "done"}


@pytest.fixture(scope="module")
def kilo_client():
    if os.getenv("RUN_KILO_LIVE_TESTS") != "1":
        pytest.skip("live Kilo tests require RUN_KILO_LIVE_TESTS=1")
    from app.config.settings import get_settings
    from app.integrations.kilo_gateway import get_kilo_client

    get_settings.cache_clear()
    client = get_kilo_client()
    if not client.is_configured():
        pytest.skip("Kilo Gateway is not configured in this environment")
    return client


def test_live_gateway_roundtrip(kilo_client):
    response = kilo_client.chat(
        messages=[{"role": "user", "content": "Reply with exactly the word: ok"}],
        temperature=0.0,
        max_tokens=256,
    )
    assert response["status"] in {"success", "rate_limited", "timeout"}
    if response["status"] == "success":
        assert response.get("content")


def test_live_gateway_agent02_extraction(kilo_client):
    from app.agents.agent_02.llm import extract_request

    result = extract_request("I need annual leave from 2026-12-28 to 2026-12-31")
    assert result["status"] == "success"
    draft = result["draft"]
    assert draft is not None
    assert draft.get("leave_type") or draft.get("missing_fields") is not None


def test_live_gateway_candidate_selection(kilo_client):
    from app.agents.agent_02.llm import select_candidate
    from app.agents.agent_02.schemas import CandidateView

    candidates = [
        CandidateView(
            candidate_id="cand_1",
            employee_ref="employee_1",
            requested_start="2026-12-28",
            requested_end="2026-12-31",
            deterministic_score=0.9,
            reasons=["feasible"],
        ),
        CandidateView(
            candidate_id="cand_2",
            employee_ref="employee_2",
            requested_start="2026-12-29",
            requested_end="2026-12-31",
            deterministic_score=0.8,
            reasons=["feasible"],
        ),
    ]
    result = select_candidate(candidates, deterministic_winner="cand_1")
    assert result["status"] == "success"
    assert result["selection"]["selected_candidate_id"] in {"cand_1", "cand_2"}
