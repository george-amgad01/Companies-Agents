"""Agent 04 (CV & Role) implementation following the BaseAgent contract.

Screens 1 to 10 CVs against a company-defined job description and
optional scoring_config using deterministic extraction and explainable
scoring. Never logs CV content or personal data, and never echoes CV
content in error messages.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from pydantic import ValidationError

from app.agents.agent_04.schemas import (
    Agent04Input,
    Agent04Output,
    CandidateEvaluationReport,
    FailedCandidateEntry,
    RankedCandidateEntry,
)
from app.agents.agent_04.tools import evaluate_single_cv
from app.agents.base.base_agent import BaseAgent
from app.core.logging import get_logger

logger = get_logger(__name__)


def _format_validation_error(exc: ValidationError) -> str:
    """Format Pydantic validation errors safely without echoing input CV text."""
    parts: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(segment) for segment in err.get("loc", ()))
        msg = err.get("msg", "Invalid value")
        parts.append(f"{loc}: {msg}" if loc else msg)
    return "; ".join(parts) if parts else "Invalid input payload."


class Agent04(BaseAgent):
    """CV & Role screening agent implementing BaseAgent."""

    agent_id = "agent_04"
    name = "CV & Role"
    description = (
        "Screens 1 to 10 CVs (PDF, DOCX, TXT, or text in English/Arabic) against a "
        "customizable job description and scoring_config, returning explainable "
        "scores, ranked candidates, and advisory human-review recommendations."
    )
    agent_type = None
    status = "registered"
    implementation_status = "pending_configuration"
    registration_status = "registered"
    capabilities: list[str] = [
        "cv_text_extraction",
        "skills_matching",
        "experience_estimation",
        "explainable_scoring",
        "candidate_ranking",
    ]
    input_schema: Dict[str, Any] = Agent04Input.model_json_schema()
    output_schema: Dict[str, Any] = Agent04Output.model_json_schema()
    permission_requirements: list[str] = ["cv:read", "cv:score"]
    execution_interface = "orchestrator_dispatch"

    def __init__(self) -> None:
        super().__init__()
        self._last_validation_error: Optional[str] = None

    def _parse_input(self, input: Any) -> Optional[Agent04Input]:
        """Validate request-level input and record any safe error message."""
        self._last_validation_error = None
        if not isinstance(input, dict):
            self._last_validation_error = "Invalid input: expected a JSON object."
            return None
        try:
            return Agent04Input.model_validate(input)
        except ValidationError as exc:
            self._last_validation_error = _format_validation_error(exc)
            return None
        except Exception as exc:  # pragma: no cover - defensive
            self._last_validation_error = f"Invalid input: {exc}"
            return None

    def validate_input(self, input: Dict[str, Any]) -> bool:
        """Validate top-level input using Agent04Input."""
        return self._parse_input(input) is not None

    def execute(self, input: Dict[str, Any]) -> Dict[str, Any]:
        """Screen and rank 1 to 10 CVs; return a JSON-serializable dict."""
        parsed = self._parse_input(input)
        if parsed is None:
            message = self._last_validation_error or "Invalid input payload."
            return self.report_error(ValueError(message))

        valid_cvs, failed_candidates = parsed.partition_cvs()

        evaluated: list[tuple[int, CandidateEvaluationReport]] = []
        for idx, cv_obj in valid_cvs:
            candidate_id = f"cv_{idx}"
            try:
                report = evaluate_single_cv(
                    candidate_id=candidate_id,
                    cv=cv_obj,
                    job_description=parsed.job_description,
                    scoring_config=parsed.scoring_config,
                )
                evaluated.append((idx, report))
            except Exception as exc:
                failed_candidates.append(
                    FailedCandidateEntry(
                        candidate_id=candidate_id,
                        candidate_label=cv_obj.candidate_label,
                        cv_filename=cv_obj.cv_filename,
                        reason=str(exc),
                    )
                )

        if not evaluated:
            reasons = "; ".join(
                f"{item.candidate_id}: {item.reason}" for item in failed_candidates
            )
            return self.report_error(
                ValueError(f"All submitted CVs failed validation or extraction ({reasons}).")
            )

        # Rank descending by match_score, then more matched skills, fewer missing skills, stable order
        evaluated.sort(
            key=lambda pair: (
                -pair[1].match_score,
                -len(pair[1].matched_skills),
                len(pair[1].missing_skills),
                pair[0],
            )
        )

        ranked_entries = [
            RankedCandidateEntry(
                rank=rank_idx,
                candidate_id=report.candidate_id,
                candidate_label=report.candidate_label,
                candidate_name=report.candidate_info.name,
                match_score=report.match_score,
                recommendation=report.recommendation,
                report=report,
            )
            for rank_idx, (_, report) in enumerate(evaluated, start=1)
        ]

        mode = "single" if len(parsed.cvs) == 1 else "batch_ranked"
        evaluation = ranked_entries[0].report if mode == "single" else None

        output = Agent04Output(
            mode=mode,
            job_title=parsed.job_description.title,
            total_submitted=len(parsed.cvs),
            evaluated_count=len(ranked_entries),
            failed_count=len(failed_candidates),
            scoring_config_used=parsed.scoring_config,
            min_score_threshold=parsed.job_description.min_score_threshold,
            evaluation=evaluation,
            ranked_candidates=ranked_entries,
            failed_candidates=failed_candidates,
        )

        logger.info(
            "Agent04 completed screening: evaluated=%d failed=%d",
            output.evaluated_count,
            output.failed_count,
        )
        return output.model_dump(mode="json")
