"""Unit tests for Agent 04 (CV & Role) deterministic screening tools."""

from __future__ import annotations

import base64
import datetime
import io
import os
import sys

import docx
import pytest
from pypdf import PdfWriter

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from app.agents.agent_04.schemas import (
    CVDocumentInput,
    JobDescriptionInput,
    ScoringConfig,
)
from app.agents.agent_04.tools import (
    detect_language,
    evaluate_single_cv,
    extract_candidate_info,
    extract_experience_years,
    extract_text_from_file_bytes,
    list_tools,
    match_skills,
)


def _make_pdf_bytes(text: str) -> bytes:
    """Create a minimal valid PDF containing extractable ASCII text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    lines = escaped.splitlines() or [escaped]
    stream_cmds = ["BT", "/F1 12 Tf", "72 740 Td", "16 TL"]
    for idx, line in enumerate(lines):
        if idx == 0:
            stream_cmds.append(f"({line}) Tj")
        else:
            stream_cmds.append(f"T* ({line}) Tj")
    stream_cmds.append("ET")
    stream_data = "\n".join(stream_cmds).encode("latin-1")

    objects: list[bytes] = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        b"4 0 obj\n<< /Length "
        + str(len(stream_data)).encode("ascii")
        + b" >>\nstream\n"
        + stream_data
        + b"\nendstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_start = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return buf.getvalue()


def _make_blank_pdf_bytes() -> bytes:
    """Create a valid PDF with one blank/image-only page and no text."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_encrypted_pdf_bytes(password: str = "secret123") -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt(password)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_docx_bytes(paragraphs: list[str]) -> bytes:
    doc = docx.Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _sample_jd() -> JobDescriptionInput:
    return JobDescriptionInput(
        title="Backend Python Engineer",
        description="Build scalable REST APIs using Python, Flask, PostgreSQL, and Docker.",
        required_skills=["Python", "Flask", "PostgreSQL", "Docker"],
        nice_to_have_skills=["Redis", "Machine Learning"],
        min_years_experience=3.0,
        min_score_threshold=70.0,
    )


def test_extract_pdf_docx_and_txt_formats():
    pdf_bytes = _make_pdf_bytes("Fake Candidate\nfake@example.com\nPython Flask Docker")
    assert "Python Flask Docker" in extract_text_from_file_bytes(pdf_bytes, "cv.pdf")

    docx_bytes = _make_docx_bytes(["Fake Candidate", "Skills: Python, PostgreSQL, Redis"])
    assert "PostgreSQL" in extract_text_from_file_bytes(docx_bytes, "cv.docx")

    txt_utf8 = "Fake Candidate\nSkills: Python".encode("utf-8")
    assert "Python" in extract_text_from_file_bytes(txt_utf8, "cv.txt")

    txt_bom = "\ufeffFake Candidate\nPython".encode("utf-8-sig")
    extracted_bom = extract_text_from_file_bytes(txt_bom, "cv.txt")
    assert extracted_bom.startswith("Fake Candidate")

    txt_cp1256 = "الاسم: مرشح تجريبي\nخبرة 4 سنوات في بايثون".encode("cp1256")
    extracted_ar = extract_text_from_file_bytes(txt_cp1256, "arabic.txt")
    assert "بايثون" in extracted_ar


def test_extract_handles_corrupt_empty_encrypted_image_and_mismatch_files():
    with pytest.raises(ValueError, match="empty"):
        extract_text_from_file_bytes(b"", "empty.txt")

    with pytest.raises(ValueError, match="empty"):
        extract_text_from_file_bytes(b"   \n  ", "blank.txt")

    with pytest.raises(ValueError, match="corrupted"):
        extract_text_from_file_bytes(b"%PDF-1.4\ncorrupted-garbage", "bad.pdf")

    with pytest.raises(ValueError, match="does not match .pdf"):
        extract_text_from_file_bytes(_make_docx_bytes(["hello"]), "fake.pdf")

    with pytest.raises(ValueError, match="does not match .docx"):
        extract_text_from_file_bytes(_make_pdf_bytes("hello"), "fake.docx")

    with pytest.raises(ValueError, match="binary"):
        extract_text_from_file_bytes(_make_pdf_bytes("hello"), "fake.txt")

    with pytest.raises(ValueError, match="password-protected"):
        extract_text_from_file_bytes(_make_encrypted_pdf_bytes(), "locked.pdf")

    with pytest.raises(ValueError, match="image-only"):
        extract_text_from_file_bytes(_make_blank_pdf_bytes(), "scanned.pdf")

    empty_docx = _make_docx_bytes(["   "])
    with pytest.raises(ValueError, match="no extractable text"):
        extract_text_from_file_bytes(empty_docx, "empty.docx")


def test_skill_matching_avoids_false_positives_and_uses_aliases():
    cv_text = (
        "Frontend developer experienced with JavaScript, React, Node, Postgres, and ML. "
        "Option c is preferred. Candidate A. R. Tester."
    )
    matched, missing = match_skills(
        cv_text,
        ["Java", "JavaScript", "C", "R", "NodeJS", "PostgreSQL", "Machine Learning"],
    )
    assert "JavaScript" in matched
    assert "NodeJS" in matched
    assert "PostgreSQL" in matched
    assert "Machine Learning" in matched
    assert "Java" in missing  # JavaScript must NOT match Java
    assert "C" in missing     # React / "Option c" must NOT match C
    assert "R" in missing     # React / "A. R." must NOT match R

    # Explicit C and R must match cleanly
    matched_cr, missing_cr = match_skills("Skills: C, C++, R, Python", ["C", "C++", "R", "Java"])
    assert set(matched_cr) == {"C", "C++", "R"}
    assert missing_cr == ["Java"]


def test_experience_date_range_overlap_and_arabic_and_unknown():
    # Two overlapping roles: Jan 2020 - Dec 2022 (36 mos) + Jun 2021 - Dec 2021 (overlaps) = 3.0 yrs
    # Plus Education 2015 - 2019 which must be ignored.
    cv_overlap = (
        "Education: B.Sc. Computer Science (2015 - 2019)\n"
        "Backend Engineer | Jan 2020 - Dec 2022\n"
        "Freelance Consultant | Jun 2021 - Dec 2021\n"
    )
    years, _ = extract_experience_years(cv_overlap, today=datetime.date(2026, 12, 5))
    assert years == 3.0

    # Present keyword
    cv_present = "Software Engineer | Jan 2024 - Present"
    years_present, _ = extract_experience_years(cv_present, today=datetime.date(2026, 12, 5))
    assert years_present == 3.0

    # Arabic digits & statement
    cv_arabic = "مطور برمجيات\nخبرة ٤ سنوات في تطوير الأنظمة"
    years_ar, _ = extract_experience_years(cv_arabic)
    assert years_ar == 4.0

    # Unknown experience (no numbers or date ranges)
    years_unknown, reason = extract_experience_years("Skills: Python, Flask, SQL. Motivated learner.")
    assert years_unknown is None
    assert "could not be reliably determined" in reason


def test_good_cv_from_docx_and_weak_cv_scoring():
    jd = _sample_jd()

    good_docx = _make_docx_bytes(
        [
            "Samira Test",
            "samira@example.com | +20 100 123 4567",
            "Backend Python Engineer with 4 years of experience.",
            "Skills: Python, Flask, Postgres, Docker, Redis, ML, REST APIs.",
        ]
    )
    good_b64 = base64.b64encode(good_docx).decode("ascii")
    good_report = evaluate_single_cv(
        candidate_id="cv_1",
        cv=CVDocumentInput(candidate_label="Samira", cv_file_base64=good_b64, cv_filename="samira.docx"),
        job_description=jd,
        scoring_config=ScoringConfig(),
    )
    assert good_report.match_score >= 85.0
    assert good_report.recommendation.label == "recommended_for_interview"
    assert good_report.recommendation.meets_threshold is True
    assert good_report.candidate_info.email == "samira@example.com"
    assert good_report.matched_skills == ["Python", "Flask", "PostgreSQL", "Docker"]
    assert good_report.missing_skills == []
    assert good_report.kilo_gateway_used is False

    weak_report = evaluate_single_cv(
        candidate_id="cv_2",
        cv=CVDocumentInput(
            candidate_label="Weak",
            cv_text="Junior Designer\n1 year of experience in Photoshop and Illustrator.",
        ),
        job_description=jd,
        scoring_config=ScoringConfig(),
    )
    assert weak_report.match_score < 30.0
    assert weak_report.recommendation.label == "needs_human_review"
    assert weak_report.recommendation.meets_threshold is False
    assert "rejected" not in weak_report.recommendation.label
    assert len(weak_report.missing_skills) == 4


def test_arabic_and_mixed_language_cvs():
    jd = JobDescriptionInput(
        title="مهندس برمجيات بايثون",
        description="تطوير واجهات برمجة التطبيقات باستخدام بايثون و بوستجرس و دوكر",
        required_skills=["Python", "PostgreSQL", "Docker"],
        min_years_experience=2,
    )
    ar_cv = CVDocumentInput(
        candidate_label="Arabic Candidate",
        cv_text="الاسم: طارق اختبار\nالبريد: tarek@example.com\nخبرة 3 سنوات\nالمهارات: بايثون، بوستجرس، دوكر",
    )
    ar_report = evaluate_single_cv("cv_1", ar_cv, jd, ScoringConfig())
    assert ar_report.detected_language == "ar"
    assert ar_report.matched_skills == ["Python", "PostgreSQL", "Docker"]
    assert ar_report.relevant_experience_years == 3.0
    assert ar_report.match_score >= 85.0

    mixed_cv = CVDocumentInput(
        candidate_label="Mixed Candidate",
        cv_text="مطور تطبيقات Backend Engineer\nخبرة 2 years in Python and Docker and PostgreSQL",
    )
    mixed_report = evaluate_single_cv("cv_2", mixed_cv, jd, ScoringConfig())
    assert mixed_report.detected_language == "mixed"


def test_unknown_experience_is_not_scored_as_zero_and_custom_weights_apply():
    jd = _sample_jd()
    cv_no_exp = CVDocumentInput(
        candidate_label="No Exp Stated",
        cv_text="Skills: Python, Flask, PostgreSQL, Docker, Redis, ML. Build scalable REST APIs.",
    )
    report = evaluate_single_cv("cv_1", cv_no_exp, jd, ScoringConfig())
    assert report.relevant_experience_years is None
    assert report.score_breakdown.experience.status == "unknown"
    assert report.score_breakdown.experience.raw_score is None
    assert report.score_breakdown.experience.weighted_points == 0.0
    assert "unknown" in report.score_breakdown.experience.explanation.lower()
    # Because all other criteria match 100% and unknown experience is excluded from denominator,
    # score must remain high (not penalized by a silent 0 on 25% weight).
    assert report.match_score >= 90.0

    # Now test custom company weights: 90% required_skills, 10% experience, 0% nice_to_have, 0% role_relevance
    partial_cv = CVDocumentInput(
        candidate_label="Custom Weight Check",
        cv_text="Python Flask developer with 3 years of experience.",
    )
    custom_cfg = ScoringConfig(
        required_skills_weight=90.0,
        experience_weight=10.0,
        nice_to_have_skills_weight=0.0,
        role_relevance_weight=0.0,
    )
    custom_report = evaluate_single_cv("cv_2", partial_cv, jd, custom_cfg)
    # 2/4 required skills = 50% * 90 = 45.0; 3/3 yrs exp = 100% * 10 = 10.0 => 55.0 exact
    assert custom_report.match_score == 55.0
    assert custom_report.scoring_config_used == custom_cfg
    assert custom_report.score_breakdown.role_relevance.status == "not_applicable"


def test_contact_info_and_declared_tools():
    info = extract_candidate_info("Name: Layla Demo\nlayla.demo@example.org\n+966 50 123 4567")
    assert info.name == "Layla Demo"
    assert info.email == "layla.demo@example.org"
    assert info.phone == "+966 50 123 4567"

    tools = list_tools()
    assert len(tools) >= 5
    names = {t["name"] for t in tools}
    assert "extract_text_from_file_bytes" in names
    assert "calculate_match_score" in names
