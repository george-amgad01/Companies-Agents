"""Unit tests for Agent 04 (CV & Role) Pydantic schemas and batch resilience."""

from __future__ import annotations

import base64
import os
import sys

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_04.schemas import (
    DEFAULT_CONSIDER_THRESHOLD,
    DEFAULT_RECOMMEND_THRESHOLD,
    MAX_CV_BYTES,
    MAX_CVS_PER_REQUEST,
    MAX_TOTAL_REQUEST_BYTES,
    MIN_MATCH_CONFIDENCE_AUTO,
    THRESHOLD_CONSIDER_BAND,
    Agent04Input,
    Agent04Output,
    CriterionScore,
    CVDocumentInput,
    FailedCandidateEntry,
    LLMAnalysisPayload,
    ScoringConfig,
    SkillMatchDetail,
)


def _valid_job_description() -> dict:
    return {
        "title": "Backend Python Developer",
        "description": "Build REST APIs using Flask and PostgreSQL.",
        "required_skills": ["Python", "Flask", "PostgreSQL"],
        "nice_to_have_skills": ["Docker"],
        "min_years_experience": 2,
        "min_score_threshold": 70,
    }


def test_valid_input_defaults_and_batch():
    sample_pdf_b64 = base64.b64encode(b"%PDF-1.4 sample content").decode("ascii")
    payload = {
        "job_description": _valid_job_description(),
        "cvs": [
            {"candidate_label": "CV-1", "cv_text": "Python Flask developer with 3 years."},
            {
                "candidate_label": "CV-2",
                "cv_file_base64": sample_pdf_b64,
                "cv_filename": "resume.PDF",
            },
        ],
    }
    parsed = Agent04Input(**payload)
    valid, failed = parsed.partition_cvs()
    assert len(valid) == 2
    assert failed == []
    assert parsed.scoring_config.required_skills_weight == 55.0
    assert parsed.scoring_config.experience_weight == 25.0
    assert parsed.scoring_config.nice_to_have_skills_weight == 10.0
    assert parsed.scoring_config.role_relevance_weight == 10.0
    assert DEFAULT_RECOMMEND_THRESHOLD == 75.0
    assert DEFAULT_CONSIDER_THRESHOLD == 50.0
    assert THRESHOLD_CONSIDER_BAND == 15.0


def test_custom_scoring_config_with_zero_role_relevance():
    cfg = ScoringConfig(
        required_skills_weight=60,
        experience_weight=30,
        nice_to_have_skills_weight=10,
        role_relevance_weight=0,
    )
    assert cfg.role_relevance_weight == 0.0


def test_missing_job_description_rejected():
    with pytest.raises(ValidationError):
        Agent04Input(cvs=[{"cv_text": "Python developer"}])


def test_weights_not_summing_to_100_rejected():
    with pytest.raises(ValidationError, match="sum to 100.0"):
        ScoringConfig(
            required_skills_weight=50,
            experience_weight=25,
            nice_to_have_skills_weight=10,
            role_relevance_weight=5,
        )


def test_too_many_cvs_rejected():
    cvs = [{"cv_text": f"Candidate {i} Python"} for i in range(MAX_CVS_PER_REQUEST + 1)]
    assert len(cvs) == 11
    with pytest.raises(ValidationError):
        Agent04Input(job_description=_valid_job_description(), cvs=cvs)


def test_empty_cvs_list_rejected():
    with pytest.raises(ValidationError):
        Agent04Input(job_description=_valid_job_description(), cvs=[])


def test_wrong_extension_rejected_at_cv_level():
    sample_b64 = base64.b64encode(b"not a cv").decode("ascii")
    with pytest.raises(ValidationError, match="Unsupported file extension"):
        CVDocumentInput(cv_file_base64=sample_b64, cv_filename="malware.exe")


def test_oversized_single_cv_rejected_at_cv_level():
    oversized_bytes = b"a" * (MAX_CV_BYTES + 1)
    oversized_b64 = base64.b64encode(oversized_bytes).decode("ascii")
    with pytest.raises(ValidationError, match="5 MB"):
        CVDocumentInput(cv_file_base64=oversized_b64, cv_filename="huge.txt")


def test_oversized_total_request_rejected():
    # Each CV is 4.5 MB (under 5 MB each), but 5 CVs = 22.5 MB (> 20 MB total).
    chunk = b"x" * 4_500_000
    chunk_b64 = base64.b64encode(chunk).decode("ascii")
    cvs = [
        {"cv_file_base64": chunk_b64, "cv_filename": f"cv_{i}.txt"}
        for i in range(5)
    ]
    assert 5 * len(chunk) > MAX_TOTAL_REQUEST_BYTES
    with pytest.raises(ValidationError, match="20 MB"):
        Agent04Input(job_description=_valid_job_description(), cvs=cvs)


def test_no_cv_source_rejected_at_cv_level():
    with pytest.raises(ValidationError, match="cv_text"):
        CVDocumentInput(candidate_label="Empty")


def test_base64_without_filename_rejected_at_cv_level():
    sample_b64 = base64.b64encode(b"hello").decode("ascii")
    with pytest.raises(ValidationError, match="cv_filename"):
        CVDocumentInput(cv_file_base64=sample_b64)


def test_unknown_field_like_cv_file_path_rejected():
    with pytest.raises(ValidationError):
        CVDocumentInput(cv_text="Python", cv_file_path="/etc/passwd")
    with pytest.raises(ValidationError):
        Agent04Input(
            job_description=_valid_job_description(),
            cv={"cv_text": "Python"},
            cvs=[{"cv_text": "Python"}],
        )


def test_batch_resilience_one_bad_cv_among_valid_ones():
    sample_b64 = base64.b64encode(b"bad binary").decode("ascii")
    parsed = Agent04Input(
        job_description=_valid_job_description(),
        cvs=[
            {"candidate_label": "Valid One", "cv_text": "Python Flask developer 3 years"},
            {"candidate_label": "Bad Extension", "cv_file_base64": sample_b64, "cv_filename": "bad.exe"},
            {"candidate_label": "Valid Two", "cv_text": "PostgreSQL Python 4 years"},
        ],
    )
    valid, failed = parsed.partition_cvs()
    assert len(valid) == 2
    assert [idx for idx, _ in valid] == [1, 3]
    assert len(failed) == 1
    assert failed[0].candidate_id == "cv_2"
    assert failed[0].candidate_label == "Bad Extension"
    assert failed[0].cv_filename == "bad.exe"
    assert "Unsupported file extension" in failed[0].reason


def test_batch_resilience_all_cvs_bad():
    parsed = Agent04Input(
        job_description=_valid_job_description(),
        cvs=[
            {"candidate_label": "No Source"},
            {"candidate_label": "Unknown Field", "cv_text": "hi", "cv_file_path": "/tmp/a"},
        ],
    )
    valid, failed = parsed.partition_cvs()
    assert valid == []
    assert len(failed) == 2
    assert failed[0].candidate_label == "No Source"
    assert failed[1].candidate_label == "Unknown Field"


def test_unknown_experience_criterion_and_failed_candidates_output():
    exp_unknown = CriterionScore(
        status="unknown",
        raw_score=None,
        weight=25.0,
        weighted_points=0.0,
        explanation="Experience not stated; excluded from denominator.",
    )
    assert exp_unknown.status == "unknown"
    assert exp_unknown.raw_score is None

    out = Agent04Output(
        job_title="Backend Python Developer",
        total_submitted=2,
        evaluated_count=1,
        failed_count=1,
        scoring_config_used=ScoringConfig(),
        ranked_candidates=[],
        failed_candidates=[
            FailedCandidateEntry(
                candidate_id="cv_2",
                candidate_label="Bad PDF",
                cv_filename="broken.pdf",
                reason="Corrupt PDF header",
            )
        ],
    )
    assert out.failed_count == 1
    assert out.failed_candidates[0].reason == "Corrupt PDF header"


def test_skill_match_detail_validation_and_low_confidence_review_flag():
    exact = SkillMatchDetail(
        required_skill="Python",
        cv_skill="Python 3",
        match_type="exact",
        evidence="Built REST APIs using Python 3 and Flask.",
        confidence=0.95,
    )
    assert exact.needs_review is False

    low_conf = SkillMatchDetail(
        required_skill="Kubernetes",
        cv_skill="Container orchestration",
        match_type="semantic",
        evidence="Managed container orchestration in staging.",
        confidence=MIN_MATCH_CONFIDENCE_AUTO - 0.1,
    )
    assert low_conf.needs_review is True

    missing = SkillMatchDetail(
        required_skill="GraphQL",
        cv_skill="should be cleared",
        match_type="missing",
        confidence=0.9,
    )
    assert missing.cv_skill is None

    # Accepted match without evidence must fail validation
    with pytest.raises(ValidationError, match="evidence"):
        SkillMatchDetail(
            required_skill="Docker",
            cv_skill="Docker",
            match_type="exact",
            evidence="   ",
            confidence=0.9,
        )

    # Confidence outside [0, 1] must fail validation
    with pytest.raises(ValidationError):
        SkillMatchDetail(
            required_skill="Docker",
            match_type="missing",
            confidence=1.5,
        )


def test_llm_analysis_payload_distinguishes_experience_kinds():
    payload = LLMAnalysisPayload(
        extraction={
            "skills": [{"skill": "Python", "evidence": "3 years Python"}],
            "work_experience": [
                {
                    "role_title": "Backend Intern",
                    "organization": "Acme",
                    "kind": "internship",
                    "start_date": "2022-06",
                    "end_date": "2022-09",
                    "duration_months": 3,
                    "evidence": "Backend Intern at Acme (Jun 2022 - Sep 2022)",
                },
                {
                    "role_title": "Software Engineer",
                    "organization": "Beta Corp",
                    "kind": "employment",
                    "start_date": "2023-01",
                    "end_date": "Present",
                    "evidence": "Software Engineer at Beta Corp (2023-01 - Present)",
                },
            ],
            "projects": [
                {
                    "name": "Task Tracker",
                    "technologies": ["Flask", "SQLite"],
                    "evidence": "Built Task Tracker using Flask and SQLite.",
                }
            ],
        },
        skill_matches=[
            {
                "required_skill": "Python",
                "cv_skill": "Python",
                "match_type": "exact",
                "evidence": "3 years Python",
                "confidence": 0.98,
            }
        ],
    )
    assert payload.extraction.work_experience[0].kind == "internship"
    assert payload.extraction.work_experience[1].kind == "employment"
    assert payload.extraction.projects[0].name == "Task Tracker"
