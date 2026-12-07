# Agent 04 — CV & Role (CV Screening): Specification

Status: implemented and tested. Identity: `agent_id = "agent_04"`, folder `cv_role`,
frontend route `/agents/cv_role`.

## 1. Purpose

Screens 1 to 10 CVs against one job description and returns, for each candidate,
an explainable match score (0-100), matched and missing skills, estimated
experience, strengths, weaknesses and an advisory recommendation. When several
CVs are sent, candidates are returned ranked, best first.

The agent is **advisory only**. It never rejects a candidate automatically.
The final decision always belongs to a human reviewer.

## 2. How it runs

- Fully deterministic Python. No LLM and no Kilo Gateway call is made, so CV
  content is never sent to any external service (`kilo_gateway_used` is always `false`).
- Called through the existing platform: `POST /api/tasks` with `agent_id = "agent_04"`,
  then `GET /api/tasks/{task_id}`.

## 3. Input (`input` field of the task)

```json
{
  "job_description": {
    "title": "Backend Python Developer",
    "description": "Build REST APIs with Flask and PostgreSQL.",
    "required_skills": ["Python", "Flask", "PostgreSQL"],
    "nice_to_have_skills": ["Docker"],
    "min_years_experience": 2,
    "min_score_threshold": 70
  },
  "scoring_config": {
    "required_skills_weight": 55,
    "experience_weight": 25,
    "nice_to_have_skills_weight": 10,
    "role_relevance_weight": 10
  },
  "cvs": [
    { "candidate_label": "Candidate A", "cv_text": "..." },
    { "candidate_label": "Candidate B", "cv_file_base64": "<base64>", "cv_filename": "b.pdf" }
  ]
}
```

| Field | Rules |
|---|---|
| `job_description.title`, `description` | Required, non-empty. |
| `job_description.required_skills` | Required, at least 1 skill. |
| `job_description.nice_to_have_skills` | Optional. |
| `job_description.min_years_experience` | Optional, 0 to 50, default 0. |
| `job_description.min_score_threshold` | Optional, 0 to 100. Used only to label recommendations. |
| `scoring_config` | Optional. Four weights, each 0 to 100, must sum to 100. If omitted the defaults above (55 / 25 / 10 / 10) are used. `role_relevance_weight` may be 0. |
| `cvs` | Required list of 1 to 10 items. Each item has `candidate_label` (optional) and either `cv_text` or `cv_file_base64` + `cv_filename`. |

Limits: 10 CVs per request, 5 MB per CV, 20 MB total (decoded). Allowed file
types: `.pdf`, `.docx`, `.txt`. The platform request limit is 32 MB (Flask and nginx).
Unknown fields (for example `cv_file_path`) are rejected. File paths are not supported.

Do not put sensitive personal data in `candidate_label`; it is shown as sent.

## 4. Output (`output` field of the task)

- `mode`: `"single"` (one CV, full report also in `evaluation`) or `"batch_ranked"`.
- `ranked_candidates`: sorted by `match_score` (highest first). Ties are broken by
  more matched required skills, then fewer missing skills, then input order.
  Each entry has `rank`, `candidate_id`, `candidate_label`, `candidate_name`,
  `match_score`, `recommendation` and the full `report`.
- `failed_candidates`: CVs that could not be processed, each with `candidate_label`,
  `cv_filename` and a short `reason`. One bad CV never fails the whole request.
- `evaluated_count`, `failed_count`, `total_submitted`, `job_title`,
  `scoring_config_used`, `min_score_threshold`, `human_review_notice`.

Each `report` contains: `candidate_info` (name, email, phone: best-effort,
display only), `detected_language` (`en`, `ar`, `mixed`, `unknown`),
`extracted_skills`, `relevant_experience_years`, `matched_skills`, `missing_skills`,
`nice_to_have_matched`, `nice_to_have_missing`, `match_score`, `score_breakdown`,
`recommendation`, `strengths`, `weaknesses`, `summary`.

## 5. How the score is calculated

`match_score` is the sum of four weighted criteria. Every criterion returns its
own `raw_score` (0-100), `weight`, `weighted_points`, `status` and a plain-language
`explanation`, so the result can be checked by hand.

| Criterion | Default weight | Meaning |
|---|---|---|
| `required_skills` | 55 | Share of the required skills found in the CV. |
| `experience` | 25 | Estimated years of experience compared with the minimum. |
| `nice_to_have_skills` | 10 | Share of the optional skills found in the CV. |
| `role_relevance` | 10 | Simple keyword overlap between the CV and the job title and description. |

Skill matching is token-aware (for example "Java" does not match "JavaScript")
and uses a small alias table (for example js / javascript, postgres / postgresql,
and common Arabic equivalents). The alias table is a single constant and is easy to extend.

Experience is estimated from explicit statements ("5 years") and from work date
ranges, merging overlaps so concurrent jobs are not counted twice. If it cannot
be determined reliably, `relevant_experience_years` is `null`, the criterion
status is `unknown`, and it is excluded from the score instead of being scored as zero.

## 6. Recommendation labels (advisory)

| Label | Without a threshold | With `min_score_threshold` |
|---|---|---|
| `recommended_for_interview` | score >= 75 | score >= threshold |
| `consider_with_reservations` | 50 to 74.99 | within 15 points below the threshold |
| `needs_human_review` | below 50 | otherwise |

These cut-offs are named constants in `schemas.py`. A low score never means rejection.

## 7. Fairness and privacy rules

- Scoring uses only skills, experience and job relevance. Name, gender, age,
  nationality, religion, marital status and photo are never used or inferred.
- CV content, names, emails and phone numbers are never logged. Error messages
  never repeat CV content.
- The platform stores task records in memory. Raw `cv_text` and `cv_file_base64`
  are redacted from the stored task (`SENSITIVE_INPUT_KEYS` in the orchestrator)
  and are not returned by `GET /api/tasks`. The agent itself still receives the full input.

## 8. Errors

Invalid input is reported inside the output, not as an HTTP error:

```json
{ "agent_id": "agent_04", "result": "error", "error": true, "message": "job_description: Field required" }
```

**Important for clients:** the platform marks such a task `status = "completed"`
and `success = true` even when `output.error` is `true`. Frontends must check
`output.error` (and `output.result === "error"`) before showing a success state.

Per-CV problems (corrupt file, wrong extension for the content, password-protected
PDF, scanned/image-only PDF, empty file, bad encoding) go to `failed_candidates`.
If every CV fails, the whole task returns the error form above.

## 9. Known limitations

- No OCR: scanned or image-only PDFs are rejected.
- Experience extraction is heuristic; unusual date formats may give `null`.
- Skill extraction depends on the job description and the alias table; skills
  not listed there can be missed.
- English and Arabic only.
- Stored task results still contain the candidate name and email, and the API has
  no authentication yet. Use fake data until platform authentication exists.
- Task storage is in memory and is lost on restart.
- Scoring weights and thresholds are defaults chosen by the team; no official
  specification was provided. Companies can override the weights per request.

## 10. Tests

`backend/tests/unit/test_agent_04_schemas.py`, `test_agent_04_tools.py`,
`test_agent_04_agent.py` and `backend/tests/integration/test_agent_04_api.py`.
Run from `backend/`: `.\.venv\Scripts\python.exe -m pytest -q`.
