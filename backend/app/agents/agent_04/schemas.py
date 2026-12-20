"""Agent 04 (CV & Role) input and output schemas.

FAIRNESS & PRIVACY POLICY:
- Screening scores must be computed ONLY from job-relevant skills,
  relevant experience, and job-description keyword relevance.
- Never use or infer candidate name, gender, age, nationality,
  religion, marital status, or photo in scoring or recommendations.
- Never log raw CV text or sensitive candidate personal details.
- Automated scores and recommendations are advisory only; the final
  hiring decision always remains with the human reviewer.
"""

from __future__ import annotations

import base64
import binascii
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

# ---------------------------------------------------------------------------
# Configurable limits and recommendation constants
# ---------------------------------------------------------------------------
MAX_CVS_PER_REQUEST: int = 10
MAX_CV_BYTES: int = 5 * 1024 * 1024  # 5 MB per CV
MAX_TOTAL_REQUEST_BYTES: int = 20 * 1024 * 1024  # 20 MB decoded across all CVs
ALLOWED_CV_EXTENSIONS: tuple[str, ...] = (".pdf", ".docx", ".txt")

# Default scoring weights (must sum to 100.0)
DEFAULT_REQUIRED_SKILLS_WEIGHT: float = 55.0
DEFAULT_EXPERIENCE_WEIGHT: float = 25.0
DEFAULT_NICE_TO_HAVE_SKILLS_WEIGHT: float = 10.0
DEFAULT_ROLE_RELEVANCE_WEIGHT: float = 10.0
WEIGHT_SUM_TOLERANCE: float = 0.01

# Recommendation thresholds (advisory labels only — never auto-rejection)
DEFAULT_RECOMMEND_THRESHOLD: float = 75.0
DEFAULT_CONSIDER_THRESHOLD: float = 50.0
THRESHOLD_CONSIDER_BAND: float = 15.0  # Points below a custom min_score_threshold

HUMAN_REVIEW_NOTICE: str = (
    "Automated screening scores and recommendations are advisory only. "
    "No candidate is automatically rejected; final decisions rest with a human reviewer."
)

# Minimum confidence for semantic/partial skill matches without mandatory review flag
MIN_MATCH_CONFIDENCE_AUTO: float = 0.70

LLMStatusLiteral = Literal[
    "not_used",
    "used",
    "not_configured",
    "unavailable",
    "rate_limited",
    "timeout",
    "error",
    "invalid_output",
    "fallback",
]


def decode_cv_base64(encoded: str) -> bytes:
    """Decode strict base64 CV file content into raw bytes."""
    cleaned = "".join(encoded.split())
    if not cleaned:
        raise ValueError("cv_file_base64 must not be empty.")
    try:
        raw = base64.b64decode(cleaned, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("cv_file_base64 is not valid base64 data.") from exc
    if not raw:
        raise ValueError("Decoded CV file is empty (0 bytes).")
    return raw


def _normalized_skill_list(skills: list[str], field_name: str) -> list[str]:
    """Strip whitespace, reject empty items, and deduplicate case-insensitively."""
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in skills:
        stripped = item.strip()
        if not stripped:
            raise ValueError(f"{field_name} must not contain empty strings.")
        key = stripped.casefold()
        if key not in seen:
            seen.add(key)
            cleaned.append(stripped)
    return cleaned


# ---------------------------------------------------------------------------
# Input models
# ---------------------------------------------------------------------------
class CVDocumentInput(BaseModel):
    """Single CV input supplied as extracted text or base64-encoded file."""

    model_config = ConfigDict(extra="forbid")

    candidate_label: Optional[str] = Field(
        default=None,
        max_length=120,
        description="Optional caller label for identifying this CV in results.",
    )
    cv_text: Optional[str] = Field(
        default=None,
        description="Plain extracted CV text (English, Arabic, or mixed).",
    )
    cv_file_base64: Optional[str] = Field(
        default=None,
        description="Base64-encoded CV file (.pdf, .docx, or .txt), max 5 MB decoded.",
    )
    cv_filename: Optional[str] = Field(
        default=None,
        max_length=255,
        description="Original filename with extension (.pdf, .docx, or .txt).",
    )

    @field_validator("cv_filename")
    @classmethod
    def _validate_filename(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("cv_filename must not be blank.")
        ext = Path(cleaned).suffix.lower()
        if ext not in ALLOWED_CV_EXTENSIONS:
            allowed = ", ".join(ALLOWED_CV_EXTENSIONS)
            raise ValueError(
                f"Unsupported file extension '{ext or '(none)'}'. Allowed: {allowed}."
            )
        return cleaned

    @model_validator(mode="after")
    def _validate_cv_source_and_size(self) -> "CVDocumentInput":
        has_text = self.cv_text is not None and bool(self.cv_text.strip())
        has_file = self.cv_file_base64 is not None and bool(self.cv_file_base64.strip())

        if not has_text and not has_file:
            raise ValueError(
                "Each CV must provide either non-empty 'cv_text' or 'cv_file_base64'."
            )

        if has_file and not self.cv_filename:
            raise ValueError(
                "'cv_filename' (with .pdf, .docx, or .txt extension) is required when 'cv_file_base64' is provided."
            )

        if has_text and self.cv_text is not None:
            text_bytes = len(self.cv_text.encode("utf-8"))
            if text_bytes > MAX_CV_BYTES:
                raise ValueError(
                    f"cv_text exceeds the per-CV limit of {MAX_CV_BYTES} bytes (5 MB)."
                )

        if has_file and self.cv_file_base64 is not None:
            decoded = decode_cv_base64(self.cv_file_base64)
            if len(decoded) > MAX_CV_BYTES:
                raise ValueError(
                    f"Decoded CV file exceeds the per-CV limit of {MAX_CV_BYTES} bytes (5 MB)."
                )

        return self

    def byte_size(self) -> int:
        """Return the payload size in bytes for total-request limit checks."""
        total = 0
        if self.cv_file_base64:
            total += len(decode_cv_base64(self.cv_file_base64))
        elif self.cv_text:
            total += len(self.cv_text.encode("utf-8"))
        return total


class JobDescriptionInput(BaseModel):
    """Company-defined job description and screening expectations."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, max_length=200, description="Job title.")
    description: str = Field(
        ..., min_length=1, description="Role description in English and/or Arabic."
    )
    required_skills: list[str] = Field(
        ..., min_length=1, description="Mandatory skills required for the role."
    )
    nice_to_have_skills: list[str] = Field(
        default_factory=list, description="Optional preferred skills."
    )
    min_years_experience: float = Field(
        default=0.0,
        ge=0.0,
        le=50.0,
        description="Minimum years of experience expected by the company.",
    )
    min_score_threshold: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Optional score threshold (0-100) for interview recommendation.",
    )

    @field_validator("title", "description")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be blank.")
        return stripped

    @field_validator("required_skills")
    @classmethod
    def _validate_required_skills(cls, value: list[str]) -> list[str]:
        cleaned = _normalized_skill_list(value, "required_skills")
        if not cleaned:
            raise ValueError("required_skills must contain at least one skill.")
        return cleaned

    @field_validator("nice_to_have_skills")
    @classmethod
    def _validate_nice_to_have_skills(cls, value: list[str]) -> list[str]:
        return _normalized_skill_list(value, "nice_to_have_skills")


class ScoringConfig(BaseModel):
    """Customizable scoring weights summing to 100.

    role_relevance measures simple, transparent keyword overlap between
    the CV text and the job description title + description text (beyond
    explicit skill tags), and may be set to 0 if not desired.
    """

    model_config = ConfigDict(extra="forbid")

    required_skills_weight: float = Field(
        default=DEFAULT_REQUIRED_SKILLS_WEIGHT, ge=0.0, le=100.0
    )
    experience_weight: float = Field(
        default=DEFAULT_EXPERIENCE_WEIGHT, ge=0.0, le=100.0
    )
    nice_to_have_skills_weight: float = Field(
        default=DEFAULT_NICE_TO_HAVE_SKILLS_WEIGHT, ge=0.0, le=100.0
    )
    role_relevance_weight: float = Field(
        default=DEFAULT_ROLE_RELEVANCE_WEIGHT,
        ge=0.0,
        le=100.0,
        description="Keyword-overlap relevance against job title and description (0 allowed).",
    )

    @model_validator(mode="after")
    def _validate_weights_sum(self) -> "ScoringConfig":
        total = (
            self.required_skills_weight
            + self.experience_weight
            + self.nice_to_have_skills_weight
            + self.role_relevance_weight
        )
        if abs(total - 100.0) > WEIGHT_SUM_TOLERANCE:
            raise ValueError(
                f"Scoring weights must sum to 100.0 (got {total:.2f})."
            )
        return self


def _raw_item_byte_size(item: Any) -> int:
    """Estimate decoded byte size of an unvalidated CV entry for request-level caps.

    Used at request level so one malformed CV does not crash batch parsing
    before per-CV validation runs.
    """
    if isinstance(item, CVDocumentInput):
        return item.byte_size()
    if not isinstance(item, dict):
        return 0

    b64_val = item.get("cv_file_base64")
    if isinstance(b64_val, str) and b64_val.strip():
        try:
            return len(decode_cv_base64(b64_val))
        except ValueError:
            cleaned = "".join(b64_val.split())
            return (len(cleaned) * 3) // 4

    text_val = item.get("cv_text")
    if isinstance(text_val, str):
        return len(text_val.encode("utf-8"))
    return 0


class Agent04Input(BaseModel):
    """Top-level input contract for Agent 04 (1 to 10 CVs for one job).

    Validates job_description, scoring_config, CV count (1-10), and the
    20 MB total decoded size at request level. Individual CV entries are
    validated one by one via ``partition_cvs()`` so one bad CV is placed
    in ``failed_candidates`` instead of failing the entire batch.
    """

    model_config = ConfigDict(extra="forbid")

    job_description: JobDescriptionInput
    scoring_config: ScoringConfig = Field(default_factory=ScoringConfig)
    
    cvs: list[Any] = Field(
        ...,
        min_length=1,
        max_length=MAX_CVS_PER_REQUEST,
        description="List of 1 to 10 CV objects to screen against the job description.",
    )
    use_llm: bool = Field(
        default=False,
        description="Opt-in advisory AI summary. Never affects score or ranking.",
    )

    @model_validator(mode="after")
    def _validate_total_request_size(self) -> "Agent04Input":
        total_bytes = sum(_raw_item_byte_size(item) for item in self.cvs)
        if total_bytes > MAX_TOTAL_REQUEST_BYTES:
            raise ValueError(
                f"Total decoded CV size ({total_bytes} bytes) exceeds maximum "
                f"request limit of {MAX_TOTAL_REQUEST_BYTES} bytes (20 MB)."
            )
        return self

    def partition_cvs(self) -> tuple[list[tuple[int, CVDocumentInput]], list["FailedCandidateEntry"]]:
        """Validate each CV individually for batch resilience."""
        valid: list[tuple[int, CVDocumentInput]] = []
        failed: list[FailedCandidateEntry] = []

        for idx, raw_item in enumerate(self.cvs, start=1):
            candidate_id = f"cv_{idx}"
            label: Optional[str] = None
            filename: Optional[str] = None
            if isinstance(raw_item, dict):
                raw_label = raw_item.get("candidate_label")
                raw_file = raw_item.get("cv_filename")
                if isinstance(raw_label, str) and raw_label.strip():
                    label = raw_label.strip()
                if isinstance(raw_file, str) and raw_file.strip():
                    filename = raw_file.strip()
            elif isinstance(raw_item, CVDocumentInput):
                label = raw_item.candidate_label
                filename = raw_item.cv_filename

            try:
                cv_obj = (
                    raw_item
                    if isinstance(raw_item, CVDocumentInput)
                    else CVDocumentInput.model_validate(raw_item)
                )
                valid.append((idx, cv_obj))
            except (ValidationError, ValueError, TypeError) as exc:
                if isinstance(exc, ValidationError):
                    msgs = "; ".join(err.get("msg", str(err)) for err in exc.errors())
                else:
                    msgs = str(exc)
                failed.append(
                    FailedCandidateEntry(
                        candidate_id=candidate_id,
                        candidate_label=label,
                        cv_filename=filename,
                        reason=msgs,
                    )
                )

        return valid, failed


# ---------------------------------------------------------------------------
# Output models
# ---------------------------------------------------------------------------
class CandidateInfo(BaseModel):
    """Contact details extracted strictly for identification (never scored)."""

    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None


class CriterionScore(BaseModel):
    """Explainable per-criterion score entry."""

    status: Literal["evaluated", "unknown", "not_applicable"] = "evaluated"
    raw_score: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=100.0,
        description="Unweighted 0-100 criterion score, or null when status is unknown/not_applicable.",
    )
    weight: float = Field(..., ge=0.0, le=100.0)
    weighted_points: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Points contributed toward the final 0-100 score.",
    )
    explanation: str


class ScoreBreakdown(BaseModel):
    """Transparent breakdown across all four configured criteria."""

    required_skills: CriterionScore
    experience: CriterionScore
    nice_to_have_skills: CriterionScore
    role_relevance: CriterionScore


class RecommendationDetail(BaseModel):
    """Advisory screening recommendation (human reviewer holds final decision)."""

    label: Literal[
        "recommended_for_interview",
        "consider_with_reservations",
        "needs_human_review",
    ]
    meets_threshold: Optional[bool] = None
    threshold_used: Optional[float] = None
    note: str = HUMAN_REVIEW_NOTICE


# ---------------------------------------------------------------------------
# LLM structured extraction & semantic matching models (additive)
# ---------------------------------------------------------------------------
class EvidenceItem(BaseModel):
    """CV quote supporting an extracted claim or skill match."""

    claim: str = Field(..., min_length=1)
    quote: str = Field(..., min_length=1)
    verified: bool = False


class LLMCandidateInfo(BaseModel):
    """Candidate identity fields returned by LLM extraction (display only)."""

    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None


class ExtractedSkillItem(BaseModel):
    """Extracted skill paired with verbatim CV evidence."""

    skill: str = Field(..., min_length=1)
    evidence: str = Field(..., min_length=1)
    verified: bool = False


class ExtractedEducationItem(BaseModel):
    """Extracted education entry paired with CV evidence."""

    degree: Optional[str] = None
    institution: Optional[str] = None
    field_of_study: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    evidence: str = Field(..., min_length=1)
    verified: bool = False


class ExtractedExperienceItem(BaseModel):
    """Work/internship/project experience entry with explicit category."""

    role_title: Optional[str] = None
    organization: Optional[str] = None
    kind: Literal["employment", "internship", "project", "freelance", "unknown"] = "unknown"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    duration_months: Optional[int] = Field(default=None, ge=0, le=600)
    evidence: str = Field(..., min_length=1)
    verified: bool = False


class ExtractedProjectItem(BaseModel):
    """Extracted project entry paired with CV evidence."""

    name: str = Field(..., min_length=1)
    description: Optional[str] = None
    technologies: list[str] = Field(default_factory=list)
    evidence: str = Field(..., min_length=1)
    verified: bool = False


class ExtractedCertificationItem(BaseModel):
    """Extracted certification entry paired with CV evidence."""

    name: str = Field(..., min_length=1)
    issuer: Optional[str] = None
    date: Optional[str] = None
    evidence: str = Field(..., min_length=1)
    verified: bool = False


class LLMCVExtraction(BaseModel):
    """Structured information extracted from a CV with evidence citations."""

    candidate_info: LLMCandidateInfo = Field(default_factory=LLMCandidateInfo)
    skills: list[ExtractedSkillItem] = Field(default_factory=list)
    education: list[ExtractedEducationItem] = Field(default_factory=list)
    work_experience: list[ExtractedExperienceItem] = Field(default_factory=list)
    projects: list[ExtractedProjectItem] = Field(default_factory=list)
    certifications: list[ExtractedCertificationItem] = Field(default_factory=list)
    reported_experience_years: Optional[float] = Field(default=None, ge=0.0, le=50.0)
    experience_evidence: Optional[str] = None


class SkillMatchDetail(BaseModel):
    """Structured skill match comparing a JD requirement against the CV."""

    required_skill: str = Field(..., min_length=1)
    requirement_level: Literal["required", "nice_to_have"] = "required"
    cv_skill: Optional[str] = None
    match_type: Literal["exact", "semantic", "partial", "missing"]
    evidence: Optional[str] = None
    confidence: float = Field(..., ge=0.0, le=1.0)
    needs_review: bool = False
    evidence_verified: bool = False
    review_reason: Optional[str] = None

    @model_validator(mode="after")
    def _validate_match_fields(self) -> "SkillMatchDetail":
        if self.match_type == "missing":
            self.cv_skill = None
            return self

        if not (self.cv_skill and self.cv_skill.strip()):
            raise ValueError(
                f"Accepted skill match '{self.required_skill}' ({self.match_type}) requires 'cv_skill'."
            )
        if not (self.evidence and self.evidence.strip()):
            raise ValueError(
                f"Accepted skill match '{self.required_skill}' ({self.match_type}) requires 'evidence'."
            )
        if self.confidence < MIN_MATCH_CONFIDENCE_AUTO:
            self.needs_review = True
        return self


class LLMAnalysisPayload(BaseModel):
    """Validated structured response expected from the Kilo Gateway LLM layer."""

    extraction: LLMCVExtraction = Field(default_factory=LLMCVExtraction)
    skill_matches: list[SkillMatchDetail] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    areas_for_review: list[str] = Field(default_factory=list)
    suggested_interview_questions: list[str] = Field(default_factory=list)
    summary_notes: Optional[str] = None


class ExperienceAnalysis(BaseModel):
    """Structured experience breakdown distinguishing employment, internships, and projects."""

    estimated_years: Optional[float] = None
    status: Literal["evaluated", "unknown"] = "unknown"
    employment_roles_count: int = Field(default=0, ge=0)
    internship_count: int = Field(default=0, ge=0)
    project_count: int = Field(default=0, ge=0)
    explanation: str = ""
    evidence: list[str] = Field(default_factory=list)


class CandidateEvaluationReport(BaseModel):
    """Full structured CV evaluation report for a single candidate."""

    candidate_id: str
    candidate_label: Optional[str] = None
    candidate_info: CandidateInfo
    detected_language: Literal["en", "ar", "mixed", "unknown"] = "unknown"
    extracted_skills: list[str] = Field(default_factory=list)
    relevant_experience_years: Optional[float] = Field(
        default=None,
        description="Estimated years of experience, or null if not reliably stated.",
    )
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    nice_to_have_matched: list[str] = Field(default_factory=list)
    nice_to_have_missing: list[str] = Field(default_factory=list)
    match_score: float = Field(..., ge=0.0, le=100.0)
    scoring_config_used: ScoringConfig
    score_breakdown: ScoreBreakdown
    recommendation: RecommendationDetail
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    summary: str
    kilo_gateway_used: bool = False
    # Additive LLM intelligence & evidence fields (backward-compatible defaults)
    llm_status: LLMStatusLiteral = "not_configured"
    structured_extraction: Optional[LLMCVExtraction] = None
    skill_matches: list[SkillMatchDetail] = Field(default_factory=list)
    semantic_matches: list[SkillMatchDetail] = Field(default_factory=list)
    experience_analysis: Optional[ExperienceAnalysis] = None
    evidence_from_cv: list[EvidenceItem] = Field(default_factory=list)
    areas_for_review: list[str] = Field(default_factory=list)
    suggested_interview_questions: list[str] = Field(default_factory=list)
    # Optional AI summary (advisory only, never affects score or ranking)
    ai_summary: Optional[str] = None
    ai_strengths: list[str] = Field(default_factory=list)
    ai_advisory_notice: Optional[str] = None


class RankedCandidateEntry(BaseModel):
    """Ranked candidate wrapper holding rank metadata and full report."""

    rank: int = Field(..., ge=1)
    candidate_id: str
    candidate_label: Optional[str] = None
    candidate_name: Optional[str] = None
    match_score: float = Field(..., ge=0.0, le=100.0)
    recommendation: RecommendationDetail
    report: CandidateEvaluationReport


class FailedCandidateEntry(BaseModel):
    """Details for a single CV that failed extraction/validation in a batch."""

    candidate_id: str
    candidate_label: Optional[str] = None
    cv_filename: Optional[str] = None
    reason: str


class Agent04Output(BaseModel):
    """Top-level structured output returned by Agent 04."""

    agent_id: str = "agent_04"
    result: str = "completed"
    implemented: bool = True
    mode: Literal["single", "batch_ranked"] = "batch_ranked"
    job_title: str
    total_submitted: int = Field(..., ge=1)
    evaluated_count: int = Field(..., ge=0)
    failed_count: int = Field(..., ge=0)
    scoring_config_used: ScoringConfig
    min_score_threshold: Optional[float] = None
    evaluation: Optional[CandidateEvaluationReport] = None
    ranked_candidates: list[RankedCandidateEntry] = Field(default_factory=list)
    failed_candidates: list[FailedCandidateEntry] = Field(default_factory=list)
    human_review_notice: str = HUMAN_REVIEW_NOTICE
