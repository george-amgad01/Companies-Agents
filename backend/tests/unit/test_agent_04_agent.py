"""Unit and orchestrator-dispatch tests for Agent 04 (CV & Role)."""

from __future__ import annotations

import base64
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_04.schemas import MAX_CVS_PER_REQUEST
from app.agents.base.base_agent import _REGISTERED_AGENTS


@pytest.fixture(autouse=True, scope="module")
def _preserve_registry_state():
    """Keep BaseAgent._REGISTERED_AGENTS unchanged for other test modules."""
    had_existing = "agent_04" in _REGISTERED_AGENTS
    previous_cls = _REGISTERED_AGENTS.get("agent_04")
    yield
    if had_existing and previous_cls is not None:
        _REGISTERED_AGENTS["agent_04"] = previous_cls
    else:
        _REGISTERED_AGENTS.pop("agent_04", None)


def _make_agent():
    from app.agents.agent_04.agent import Agent04

    return Agent04()


def _base_jd() -> dict:
    return {
        "title": "Backend Python Developer",
        "description": "Build REST APIs with Python, Flask, PostgreSQL, and Docker.",
        "required_skills": ["Python", "Flask", "PostgreSQL", "Docker"],
        "nice_to_have_skills": ["Redis"],
        "min_years_experience": 4.0,
        "min_score_threshold": 70.0,
    }


def test_agent_metadata_and_validate_input():
    agent = _make_agent()
    assert agent.agent_id == "agent_04"
    assert agent.implementation_status == "pending_configuration"
    assert agent.validate_input(
        {"job_description": _base_jd(), "cvs": [{"cv_text": "Python developer"}]}
    ) is True
    assert agent.validate_input("not a dict") is False
    assert agent.validate_input({"cvs": [{"cv_text": "Python"}]}) is False


def test_execute_single_good_cv_and_json_serializable():
    agent = _make_agent()
    payload = {
        "job_description": _base_jd(),
        "cvs": [
            {
                "candidate_label": "Candidate One",
                "cv_text": (
                    "Name: Candidate One\n"
                    "one@example.com\n"
                    "+20 100 555 1234\n"
                    "Backend Python Developer with 5 years of experience.\n"
                    "Skills: Python, Flask, PostgreSQL, Docker, Redis, REST APIs."
                ),
            }
        ],
    }
    res = agent.execute(payload)
    # Must be strictly JSON-serializable
    dumped = json.dumps(res)
    assert isinstance(dumped, str)

    assert res["agent_id"] == "agent_04"
    assert res["result"] == "completed"
    assert res["implemented"] is True
    assert res["mode"] == "single"
    assert res["total_submitted"] == 1
    assert res["evaluated_count"] == 1
    assert res["failed_count"] == 0
    assert res["evaluation"] is not None
    assert res["evaluation"]["match_score"] >= 85.0
    assert res["evaluation"]["recommendation"]["label"] == "recommended_for_interview"
    assert res["ranked_candidates"][0]["rank"] == 1


def test_execute_batch_ranking_order():
    agent = _make_agent()
    payload = {
        "job_description": _base_jd(),
        "cvs": [
            {
                "candidate_label": "Weak",
                "cv_text": "1 year of experience. Skills: Excel.",
            },
            {
                "candidate_label": "Strong",
                "cv_text": "5 years Backend Python Developer building REST APIs with Python, Flask, PostgreSQL, Docker, Redis.",
            },
            {
                "candidate_label": "Medium",
                "cv_text": "3 years experience in Python and Flask.",
            },
        ],
    }
    res = agent.execute(payload)
    assert res["mode"] == "batch_ranked"
    assert res["evaluation"] is None
    assert [c["candidate_label"] for c in res["ranked_candidates"]] == [
        "Strong",
        "Medium",
        "Weak",
    ]
    assert [c["rank"] for c in res["ranked_candidates"]] == [1, 2, 3]


def test_execute_tie_break_by_matched_skills_then_input_order():
    agent = _make_agent()
    # Configure 50% required_skills + 50% experience, 0% others:
    # - Cand A: 2/4 skills (50%) + 4/4 exp (100%) => 75.0
    # - Cand B: 4/4 skills (100%) + 2/4 exp (50%) => 75.0
    # Tie on 75.0 -> Cand B must rank #1 (more matched skills & fewer missing skills).
    payload = {
        "job_description": _base_jd(),
        "scoring_config": {
            "required_skills_weight": 50,
            "experience_weight": 50,
            "nice_to_have_skills_weight": 0,
            "role_relevance_weight": 0,
        },
        "cvs": [
            {
                "candidate_label": "Cand A",
                "cv_text": "4 years of experience. Skills: Python, Flask.",
            },
            {
                "candidate_label": "Cand B",
                "cv_text": "2 years of experience. Skills: Python, Flask, PostgreSQL, Docker.",
            },
            {
                "candidate_label": "Cand C",
                "cv_text": "2 years of experience. Skills: Python, Flask, PostgreSQL, Docker.",
            },
        ],
    }
    res = agent.execute(payload)
    labels = [c["candidate_label"] for c in res["ranked_candidates"]]
    assert labels == ["Cand B", "Cand C", "Cand A"]
    assert res["ranked_candidates"][0]["match_score"] == 75.0
    assert res["ranked_candidates"][2]["match_score"] == 75.0


def test_execute_custom_weights_change_ranking():
    agent = _make_agent()
    cvs = [
        {
            "candidate_label": "Skills Heavy",
            "cv_text": "1 year experience. Skills: Python, Flask, PostgreSQL, Docker.",
        },
        {
            "candidate_label": "Exp Heavy",
            "cv_text": "6 years experience. Skills: Python.",
        },
    ]
    skills_first = agent.execute(
        {
            "job_description": _base_jd(),
            "scoring_config": {
                "required_skills_weight": 85,
                "experience_weight": 15,
                "nice_to_have_skills_weight": 0,
                "role_relevance_weight": 0,
            },
            "cvs": cvs,
        }
    )
    assert skills_first["ranked_candidates"][0]["candidate_label"] == "Skills Heavy"

    exp_first = agent.execute(
        {
            "job_description": _base_jd(),
            "scoring_config": {
                "required_skills_weight": 15,
                "experience_weight": 85,
                "nice_to_have_skills_weight": 0,
                "role_relevance_weight": 0,
            },
            "cvs": cvs,
        }
    )
    assert exp_first["ranked_candidates"][0]["candidate_label"] == "Exp Heavy"


def test_execute_one_bad_cv_among_valid_ones_and_all_bad():
    agent = _make_agent()
    bad_pdf_b64 = base64.b64encode(b"%PDF-1.4 corrupt content").decode("ascii")
    bad_ext_b64 = base64.b64encode(b"binary").decode("ascii")

    mixed_res = agent.execute(
        {
            "job_description": _base_jd(),
            "cvs": [
                {"candidate_label": "Corrupt PDF", "cv_file_base64": bad_pdf_b64, "cv_filename": "bad.pdf"},
                {"candidate_label": "Good Dev", "cv_text": "4 years Python, Flask, PostgreSQL, Docker."},
                {"candidate_label": "Bad Ext", "cv_file_base64": bad_ext_b64, "cv_filename": "run.exe"},
            ],
        }
    )
    assert mixed_res["result"] == "completed"
    assert mixed_res["total_submitted"] == 3
    assert mixed_res["evaluated_count"] == 1
    assert mixed_res["failed_count"] == 2
    assert mixed_res["ranked_candidates"][0]["candidate_label"] == "Good Dev"
    assert {f["candidate_label"] for f in mixed_res["failed_candidates"]} == {
        "Corrupt PDF",
        "Bad Ext",
    }

    all_bad = agent.execute(
        {
            "job_description": _base_jd(),
            "cvs": [
                {"candidate_label": "Corrupt PDF", "cv_file_base64": bad_pdf_b64, "cv_filename": "bad.pdf"},
                {"candidate_label": "No Source"},
            ],
        }
    )
    assert all_bad["error"] is True
    assert all_bad["result"] == "error"
    assert "All submitted CVs failed" in all_bad["message"]


def test_execute_invalid_requests_never_raise_and_never_echo_cv_text():
    agent = _make_agent()
    secret_marker = "PRIVATE_CV_SECRET_TEXT_998877"

    # Missing/invalid job description (with private text in CVs)
    bad_jd = agent.execute(
        {
            "cvs": [{"cv_text": f"{secret_marker} Python developer"}],
        }
    )
    assert bad_jd["error"] is True
    assert secret_marker not in bad_jd["message"]

    # 11 CVs
    too_many = agent.execute(
        {
            "job_description": _base_jd(),
            "cvs": [{"cv_text": f"Python {i}"} for i in range(MAX_CVS_PER_REQUEST + 1)],
        }
    )
    assert too_many["error"] is True

    # Total size exceeded (> 20 MB)
    chunk_b64 = base64.b64encode(b"x" * 4_500_000).decode("ascii")
    too_big = agent.execute(
        {
            "job_description": _base_jd(),
            "cvs": [{"cv_file_base64": chunk_b64, "cv_filename": f"cv{i}.txt"} for i in range(5)],
        }
    )
    assert too_big["error"] is True
    assert "20 MB" in too_big["message"]

    # Wrong weights
    bad_weights = agent.execute(
        {
            "job_description": _base_jd(),
            "scoring_config": {
                "required_skills_weight": 50,
                "experience_weight": 20,
                "nice_to_have_skills_weight": 10,
                "role_relevance_weight": 10,
            },
            "cvs": [{"cv_text": "Python"}],
        }
    )
    assert bad_weights["error"] is True
    assert "100.0" in bad_weights["message"]


def test_execute_arabic_cv_and_unknown_experience():
    agent = _make_agent()
    ar_res = agent.execute(
        {
            "job_description": {
                "title": "مهندس بايثون",
                "description": "تطوير تطبيقات بايثون و بوستجرس و دوكر",
                "required_skills": ["Python", "PostgreSQL", "Docker"],
                "min_years_experience": 3,
            },
            "cvs": [
                {
                    "candidate_label": "Arabic Dev",
                    "cv_text": "الاسم: كريم تجريبي\nخبرة 4 سنوات\nالمهارات: بايثون، بوستجرس، دوكر",
                },
                {
                    "candidate_label": "No Exp",
                    "cv_text": "المهارات: بايثون، بوستجرس، دوكر",
                },
            ],
        }
    )
    assert ar_res["evaluated_count"] == 2
    by_label = {c["candidate_label"]: c["report"] for c in ar_res["ranked_candidates"]}
    assert by_label["Arabic Dev"]["detected_language"] == "ar"
    assert by_label["Arabic Dev"]["relevant_experience_years"] == 4.0
    assert by_label["No Exp"]["relevant_experience_years"] is None
    assert by_label["No Exp"]["score_breakdown"]["experience"]["status"] == "unknown"


def test_orchestrator_dispatch_with_agent04_imported_in_test():
    from app.agents.agent_04.agent import Agent04
    from app.orchestration.orchestrator import CentralOrchestrator

    _REGISTERED_AGENTS["agent_04"] = Agent04
    orchestrator = CentralOrchestrator()
    submitted = orchestrator.submit_task(
        agent_id="agent_04",
        input={
            "job_description": _base_jd(),
            "cvs": [
                {
                    "candidate_label": "Dispatch Test",
                    "cv_text": "4 years Backend Python Developer: Python, Flask, PostgreSQL, Docker.",
                }
            ],
        },
    )
    assert submitted["agent_id"] == "agent_04"
    assert submitted["status"] == "completed"
    assert submitted["output"]["result"] == "completed"
    assert submitted["output"]["mode"] == "single"

    fetched = orchestrator.get_task(submitted["task_id"])
    assert fetched is not None
    assert fetched["output"]["evaluation"]["matched_skills"] == [
        "Python",
        "Flask",
        "PostgreSQL",
        "Docker",
    ]
