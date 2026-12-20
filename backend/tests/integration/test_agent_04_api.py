"""HTTP integration tests for Agent 04 (CV & Role), privacy redaction, and 413 handling."""

from __future__ import annotations

import base64
import io
import json
import os
import sys

import docx

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app import create_app


def _make_docx_b64(lines: list[str]) -> str:
    doc = docx.Document()
    for line in lines:
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _sample_jd() -> dict:
    return {
        "title": "Backend Python Developer",
        "description": "Build REST APIs with Python, Flask, PostgreSQL, and Docker.",
        "required_skills": ["Python", "Flask", "PostgreSQL", "Docker"],
        "nice_to_have_skills": ["Redis"],
        "min_years_experience": 3.0,
        "min_score_threshold": 70.0,
    }


def test_http_good_cv_and_stored_task_redaction():
    app = create_app()
    client = app.test_client()

    secret_cv_text = (
        "Name: Demo Applicant\n"
        "demo.applicant@example.com\n"
        "Backend Python Developer with 4 years of experience.\n"
        "Skills: Python, Flask, PostgreSQL, Docker, Redis, REST APIs."
    )
    meta_cv_text = "SENSITIVE_META_CV_TEXT_12345"

    post_resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_04",
                "input": {
                    "job_description": _sample_jd(),
                    "cvs": [
                        {
                            "candidate_label": "Demo Applicant",
                            "cv_text": secret_cv_text,
                        }
                    ],
                },
                "metadata": {"source": "api_test", "nested": {"cv_text": meta_cv_text}},
            }
        ),
        content_type="application/json",
    )
    assert post_resp.status_code == 202
    post_data = post_resp.get_json()
    assert post_data["success"] is True
    assert post_data["status"] == "completed"
    assert post_data["output"]["result"] == "completed"
    assert post_data["output"]["mode"] == "single"
    # Proves the agent received the unredacted CV text during execution
    assert post_data["output"]["evaluation"]["matched_skills"] == [
        "Python",
        "Flask",
        "PostgreSQL",
        "Docker",
    ]
    assert post_data["output"]["evaluation"]["match_score"] >= 85.0

    task_id = post_data["task_id"]

    # GET /api/tasks/{id} must NOT contain raw cv_text
    get_resp = client.get(f"/api/tasks/{task_id}")
    assert get_resp.status_code == 200
    raw_body = get_resp.get_data(as_text=True)
    assert secret_cv_text not in raw_body
    assert meta_cv_text not in raw_body

    task_data = get_resp.get_json()["task"]
    assert (
        task_data["input"]["cvs"][0]["cv_text"]
        == f"[redacted: {len(secret_cv_text)} chars]"
    )
    assert (
        task_data["metadata"]["nested"]["cv_text"]
        == f"[redacted: {len(meta_cv_text)} chars]"
    )

    # GET /api/tasks must also never return raw cv_text
    list_resp = client.get("/api/tasks")
    assert list_resp.status_code == 200
    list_raw = list_resp.get_data(as_text=True)
    assert secret_cv_text not in list_raw
    assert meta_cv_text not in list_raw


def test_http_bad_cv_returns_output_error_and_never_echoes_cv_text():
    app = create_app()
    client = app.test_client()

    canary = "CANARY_SECRET_CV_CONTENT_ABCXYZ"
    post_resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_04",
                "input": {
                    # Missing required job_description
                    "cvs": [{"candidate_label": "Bad Req", "cv_text": canary}],
                },
            }
        ),
        content_type="application/json",
    )
    assert post_resp.status_code == 202
    post_data = post_resp.get_json()
    assert post_data["output"]["error"] is True
    assert post_data["output"]["result"] == "error"
    assert canary not in json.dumps(post_data["output"])

    task_id = post_data["task_id"]
    get_resp = client.get(f"/api/tasks/{task_id}")
    assert get_resp.status_code == 200
    assert canary not in get_resp.get_data(as_text=True)


def test_http_batch_with_docx_and_one_bad_cv_redacts_base64():
    app = create_app()
    client = app.test_client()

    docx_b64 = _make_docx_b64(
        [
            "Strong Candidate",
            "5 years of experience.",
            "Skills: Python, Flask, PostgreSQL, Docker, Redis.",
        ]
    )
    weak_text = "1 year of experience in Python only."
    bad_pdf_b64 = base64.b64encode(b"%PDF-1.4 corrupt-payload").decode("ascii")

    post_resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_04",
                "input": {
                    "job_description": _sample_jd(),
                    "cvs": [
                        {"candidate_label": "Weak", "cv_text": weak_text},
                        {
                            "candidate_label": "Strong DOCX",
                            "cv_file_base64": docx_b64,
                            "cv_filename": "strong.docx",
                        },
                        {
                            "candidate_label": "Broken PDF",
                            "cv_file_base64": bad_pdf_b64,
                            "cv_filename": "broken.pdf",
                        },
                    ],
                },
            }
        ),
        content_type="application/json",
    )
    assert post_resp.status_code == 202
    post_data = post_resp.get_json()
    output = post_data["output"]
    assert output["mode"] == "batch_ranked"
    assert output["evaluated_count"] == 2
    assert output["failed_count"] == 1
    assert [c["candidate_label"] for c in output["ranked_candidates"]] == [
        "Strong DOCX",
        "Weak",
    ]
    assert output["failed_candidates"][0]["candidate_label"] == "Broken PDF"

    task_id = post_data["task_id"]
    get_resp = client.get(f"/api/tasks/{task_id}")
    assert get_resp.status_code == 200
    raw_body = get_resp.get_data(as_text=True)
    assert docx_b64 not in raw_body
    assert weak_text not in raw_body
    assert bad_pdf_b64 not in raw_body

    stored_cvs = get_resp.get_json()["task"]["input"]["cvs"]
    assert stored_cvs[0]["cv_text"] == f"[redacted: {len(weak_text)} chars]"
    assert stored_cvs[1]["cv_file_base64"] == f"[redacted: {len(docx_b64)} chars]"
    assert stored_cvs[2]["cv_file_base64"] == f"[redacted: {len(bad_pdf_b64)} chars]"


def test_other_agent_behavior_and_response_shape_unchanged():
    app = create_app()
    client = app.test_client()

    resp = client.post(
        "/api/tasks",
        data=json.dumps(
            {
                "agent_id": "agent_02",
                "input": {"leave_type": "annual", "days": 3},
            }
        ),
        content_type="application/json",
        headers={"X-Dev-Actor": "emp-1", "X-Dev-Roles": "employee", "X-Dev-Employee": "emp-1"},
    )
    assert resp.status_code == 202
    data = resp.get_json()
    assert data["status"] == "completed"
    assert data["output"]["result"] == "needs_information"
    assert data["output"]["implemented"] is True

    get_resp = client.get(f"/api/tasks/{data['task_id']}")
    assert get_resp.status_code == 200
    task = get_resp.get_json()["task"]
    assert task["input"] == {"leave_type": "annual", "days": 3}


def test_oversized_request_returns_json_413():
    app = create_app()
    assert app.config["MAX_CONTENT_LENGTH"] == 32 * 1024 * 1024

    # Temporarily lower limit on this test app instance to test 413 JSON response.
    app.config["MAX_CONTENT_LENGTH"] = 512
    client = app.test_client()
    big_payload = json.dumps(
        {
            "agent_id": "agent_04",
            "input": {"job_description": _sample_jd(), "cvs": [{"cv_text": "x" * 2048}]},
        }
    )
    resp = client.post("/api/tasks", data=big_payload, content_type="application/json")
    assert resp.status_code == 413
    assert resp.is_json is True
    data = resp.get_json()
    assert data["success"] is False
    assert data["error"] == "payload_too_large"
