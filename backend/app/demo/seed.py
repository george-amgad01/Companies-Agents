"""Deterministic, development-only demo seed data for the platform.

Safety rules enforced here:
  * refuses to run when ``AUTH_MODE=production``;
  * never drops tables or deletes user records;
  * inserts only deterministic ``demo_*`` identifiers that do not exist yet;
  * marks every row as DEMO_DATA via ``source_system`` / actor / transcript prefix;
  * repeat runs are no-ops for already seeded records.

Usage: ``python seed_demo.py`` from ``backend/`` (see docs/DEMO_ENVIRONMENT.md).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select

from app.config.settings import get_settings
from app.core.exceptions import CompanyAgentError
from app.core.logging import get_logger

logger = get_logger(__name__)

DEMO_SOURCE = "DEMO_DATA"
DEMO_ACTOR = "demo_seed"

DEMO_EMPLOYEES = [
    # (employee_id, team_id, role_code, email, display_name, entitlement_days)
    ("demo_emp_001", "demo_team_eng", "developer", "nora.demo@example.test", "Nora (Demo Employee)", 14),
    ("demo_emp_002", "demo_team_eng", "tech_lead", "omar.demo@example.test", "Omar (Demo Manager)", 18),
    ("demo_emp_003", "demo_team_eng", "developer", "sara.demo@example.test", "Sara (Demo Developer)", 12),
    ("demo_emp_004", "demo_team_hr", "hr_operator", "hala.demo@example.test", "Hala (Demo HR Reviewer)", 16),
    ("demo_emp_005", "demo_team_hr", "hr_admin", "kareem.demo@example.test", "Kareem (Demo Administrator)", 16),
]

DEMO_TEAMS = [
    ("demo_team_eng", "Engineering (DEMO DATA)", "demo_emp_002"),
    ("demo_team_hr", "People & HR (DEMO DATA)", "demo_emp_005"),
]

DEMO_IDENTITIES = [
    {
        "id": "demo-employee",
        "actor": "demo-employee",
        "employee_id": "demo_emp_001",
        "team_id": "demo_team_eng",
        "roles": ["employee"],
        "description": "Submit and view own leave requests",
    },
    {
        "id": "demo-hr",
        "actor": "demo-hr",
        "employee_id": "demo_emp_004",
        "team_id": "demo_team_hr",
        "roles": ["hr_operator", "hr_admin"],
        "description": "HR review queue, appeals, policies and autonomy controls",
    },
    {
        "id": "demo-admin",
        "actor": "demo-admin",
        "employee_id": "demo_emp_005",
        "team_id": "demo_team_hr",
        "roles": ["platform_admin"],
        "description": "Operational status and metrics only",
    },
]

DEMO_POLICY_RULES: dict[str, Any] = {
    "weekmask": ["mon", "tue", "wed", "thu", "fri"],
    "auto_approve_enabled": True,
    "max_days_per_request": 10,
    "notice_days": 0,
    "accrual_mode": "monthly",
    "monthly_accrual_days": 1,
    "source": DEMO_SOURCE,
}


def _assert_development() -> None:
    settings = get_settings()
    if settings.auth.mode.strip().lower() == "production":
        raise CompanyAgentError(
            "Demo seeding is disabled in production mode",
            code="demo_seed_forbidden",
            status_code=403,
        )


def demo_identities() -> list[dict[str, Any]]:
    return [dict(item) for item in DEMO_IDENTITIES]


def seed_leave_demo_data(repo) -> dict[str, int]:
    """Seed Agent 02 domain data. Returns counts of newly created records."""
    from app.models.leave import (
        LeaveAppeal,
        LeaveAuditEvent,
        LeaveBalanceSummary,
        LeaveCancellationRequest,
        LeaveCompanyHoliday,
        LeaveCoverageRule,
        LeaveDecisionRecord,
        LeaveEmployee,
        LeaveLedger,
        LeaveOutbox,
        LeavePolicyVersion,
        LeaveRequest,
        LeaveTeam,
        LeaveType,
    )
    from app.repositories.leave_repository import LeaveRepository

    assert isinstance(repo, LeaveRepository)
    counts: dict[str, int] = {}
    repo.init_schema()

    with repo.session_scope() as session:
        existing_teams = {row.team_id for row in session.scalars(select(LeaveTeam)).all()}
        for team_id, name, lead in DEMO_TEAMS:
            if team_id not in existing_teams:
                session.add(
                    LeaveTeam(
                        team_id=team_id,
                        name=name,
                        lead_employee_id=lead,
                        source_system=DEMO_SOURCE,
                    )
                )
                counts["teams"] = counts.get("teams", 0) + 1

        existing_employees = {
            row.employee_id for row in session.scalars(select(LeaveEmployee)).all()
        }
        for emp_id, team, role, email, name, _ in DEMO_EMPLOYEES:
            if emp_id not in existing_employees:
                session.add(
                    LeaveEmployee(
                        employee_id=emp_id,
                        team_id=team,
                        role_code=role,
                        employment_status="active",
                        hire_date=date(2021, 3, 1),
                        timezone="UTC",
                        email=email,
                        source_system=DEMO_SOURCE,
                    )
                )
                counts["employees"] = counts.get("employees", 0) + 1

        existing_types = {row.code for row in session.scalars(select(LeaveType)).all()}
        for code, label in (("annual", "Annual leave (DEMO DATA)"), ("sick", "Sick leave (DEMO DATA)")):
            if code not in existing_types:
                session.add(
                    LeaveType(
                        code=code,
                        label=label,
                        active=True,
                        requires_document=False,
                        sensitive=(code == "sick"),
                    )
                )
                counts["leave_types"] = counts.get("leave_types", 0) + 1

        existing_policies = {
            row.id for row in session.scalars(select(LeavePolicyVersion)).all()
        }
        policies = [
            ("demo_pol_annual", "annual", "demo-v1", DEMO_POLICY_RULES, True),
            (
                "demo_pol_sick",
                "sick",
                "demo-v1",
                {**DEMO_POLICY_RULES, "auto_approve_enabled": False, "sensitive": True},
                True,
            ),
        ]
        for policy_id, type_code, version, rules, approved in policies:
            if policy_id not in existing_policies:
                session.add(
                    LeavePolicyVersion(
                        id=policy_id,
                        type_code=type_code,
                        version=version,
                        effective_from=date(2020, 1, 1),
                        effective_to=date(2035, 12, 31),
                        accrual_mode="monthly",
                        rules=dict(rules),
                        source=DEMO_SOURCE,
                        approved=approved,
                        approved_by="demo_hr_owner",
                    )
                )
                counts["policies"] = counts.get("policies", 0) + 1

        existing_coverage = {
            (row.team_id, row.effective_from)
            for row in session.scalars(select(LeaveCoverageRule)).all()
        }
        for team_id, min_coverage in (("demo_team_eng", 2), ("demo_team_hr", 1)):
            key = (team_id, date(2020, 1, 1))
            if key not in existing_coverage:
                session.add(
                    LeaveCoverageRule(
                        team_id=team_id,
                        min_coverage=min_coverage,
                        critical_roles=["tech_lead"],
                        effective_from=date(2020, 1, 1),
                        source=DEMO_SOURCE,
                        approved=True,
                    )
                )
                counts["coverage_rules"] = counts.get("coverage_rules", 0) + 1

        holidays = [
            (date(2026, 12, 25), "Demo winter holiday"),
            (date(2027, 1, 1), "Demo new year"),
        ]
        existing_holidays = {
            row.holiday_date for row in session.scalars(select(LeaveCompanyHoliday)).all()
        }
        for day, label in holidays:
            if day not in existing_holidays:
                session.add(
                    LeaveCompanyHoliday(
                        holiday_date=day, region="default", label=label, effective_version="demo-v1"
                    )
                )
                counts["holidays"] = counts.get("holidays", 0) + 1

        # Deterministic entitlements via the append-only ledger.
        from app.agents.agent_02.ledger import BalanceLedgerService

        ledger = BalanceLedgerService(repo)
        for emp_id, _, _, _, _, days in DEMO_EMPLOYEES:
            key = f"demo:grant:{emp_id}"
            if session.scalars(
                select(LeaveLedger).where(LeaveLedger.idempotency_key == key)
            ).first() is None:
                ledger.grant(session, emp_id, "annual", float(days), key, actor=DEMO_ACTOR)
                counts["grants"] = counts.get("grants", 0) + 1

    for emp_id, *_ in DEMO_EMPLOYEES:
        ledger.reconcile(emp_id, "annual")

    today = date.today()
    request_specs = [
        # (id, employee, type, start offset, status, days, decision level)
        ("demo_req_approved", "demo_emp_001", "annual", 40, "APPROVED", 3, "autonomous_approval"),
        ("demo_req_in_progress", "demo_emp_003", "annual", -2, "IN_PROGRESS", 2, "autonomous_approval"),
        ("demo_req_completed", "demo_emp_002", "annual", -40, "COMPLETED", 4, "autonomous_approval"),
        ("demo_req_rejected", "demo_emp_003", "annual", 55, "REJECTED", 2, "rejected"),
        ("demo_req_review", "demo_emp_001", "annual", 20, "HUMAN_REVIEW", 3, "human_review"),
        ("demo_req_alternative", "demo_emp_003", "annual", 28, "ALTERNATIVE_PROPOSED", 2, "conflict"),
        ("demo_req_cancelled", "demo_emp_002", "annual", 70, "CANCELLED", 2, "autonomous_approval"),
    ]
    with repo.session_scope() as session:
        existing_requests = {
            row.request_id for row in session.scalars(select(LeaveRequest)).all()
        }
        for req_id, emp, leave_type, offset, status, days, level in request_specs:
            if req_id in existing_requests:
                continue
            start = today + timedelta(days=offset)
            while start.weekday() >= 5:
                start += timedelta(days=1)
            end = start + timedelta(days=max(0, days - 1))
            session.add(
                LeaveRequest(
                    request_id=req_id,
                    employee_id=emp,
                    type_code=leave_type,
                    start_date=start,
                    end_date=end,
                    working_days=float(days),
                    status=status,
                    policy_version_id="demo_pol_annual",
                    reason=f"DEMO DATA: {status.lower()} scenario",
                    idempotency_key=f"demo:req:{req_id}",
                    submitted_at=datetime.now(timezone.utc) - timedelta(days=5),
                )
            )
            counts["requests"] = counts.get("requests", 0) + 1
            session.add(
                LeaveDecisionRecord(
                    id=f"demo_dec_{req_id}",
                    request_id=req_id,
                    level=level,
                    explanation=f"DEMO DATA decision for {status.lower()} scenario",
                    policy_version="demo_pol_annual",
                    actor=DEMO_ACTOR,
                    idempotency_key=f"demo:decision:{req_id}",
                )
            )
            if status in {"APPROVED", "IN_PROGRESS"}:
                ledger.reserve(
                    session, emp, leave_type, float(days), f"demo:reserve:{req_id}", req_id
                )
            elif status == "COMPLETED":
                ledger.reserve(
                    session, emp, leave_type, float(days), f"demo:reserve:{req_id}", req_id
                )
                ledger.consume(
                    session, emp, leave_type, float(days), f"demo:consume:{req_id}", req_id
                )
            repo.append_audit(
                "leave_request", req_id, status, DEMO_ACTOR, {"demo": True}, session
            )

        # HR case and appeal for the review queue.
        if session.get(LeaveAppeal, "demo_appeal_001") is None:
            session.add(
                LeaveAppeal(
                    appeal_id="demo_appeal_001",
                    request_id="demo_req_rejected",
                    actor="demo_emp_003",
                    reason="DEMO DATA: appeal against rejection",
                    status="APPEAL_SUBMITTED",
                    original_decision_id="demo_dec_demo_req_rejected",
                    idempotency_key="demo:appeal:001",
                )
            )
            counts["appeals"] = counts.get("appeals", 0) + 1
        if session.get(LeaveCancellationRequest, "demo_cancel_001") is None:
            session.add(
                LeaveCancellationRequest(
                    cancellation_id="demo_cancel_001",
                    request_id="demo_req_cancelled",
                    status="CANCEL_COMPLETED",
                    unused_days=2.0,
                    reason="DEMO DATA: employee cancellation",
                    actor="demo_emp_002",
                    idempotency_key="demo:cancel:001",
                )
            )
            counts["cancellations"] = counts.get("cancellations", 0) + 1
        if session.scalars(
            select(LeaveOutbox).where(LeaveOutbox.event_id == "demo_evt_001")
        ).first() is None:
            session.add(
                LeaveOutbox(
                    event_id="demo_evt_001",
                    event_type="leave_request.approved",
                    payload={"request_id": "demo_req_approved", "demo": True},
                    status="DELIVERED",
                    delivered_at=datetime.now(timezone.utc),
                )
            )
            counts["outbox"] = counts.get("outbox", 0) + 1

    repo.set_config("autonomy_mode", "simulation", DEMO_ACTOR)
    repo.set_config("autonomy_kill_switch", "off", DEMO_ACTOR)
    return counts


def seed_email_demo_data() -> dict[str, int]:
    """Import the Email Agent's built-in samples using the deterministic engine."""
    from app.agents.agent_01.service import EmailAgentService
    from app.repositories.email_repository import get_email_repository

    get_email_repository().init_schema()
    service = EmailAgentService(allow_llm=False)
    before = service.stats()["total_emails"]
    result = service.load_samples(process=True)
    return {"new_emails": max(0, service.stats()["total_emails"] - before), "imported": result.get("imported_count", 0)}


def seed_meeting_demo_data() -> dict[str, int]:
    """Seed fictional meeting analyses with action items (no notifications)."""
    from app.models.meeting import Meeting
    from app.repositories.meeting_repository import get_meeting_repository

    repo = get_meeting_repository()
    repo.init_schema()
    with repo.session_scope() as session:
        existing = list(
            session.scalars(
                select(Meeting).where(Meeting.transcript.like("DEMO DATA%"))
            ).all()
        )
        if existing:
            return {"meetings": 0}
    samples = [
        {
            "transcript": "DEMO DATA sprint planning: we agreed to ship the demo on Friday. Nora will prepare the release notes by Friday.",
            "analysis": {
                "summary": "DEMO DATA: sprint planning summary",
                "decisions": [
                    {"description": "Ship the demo on Friday", "evidence": "we agreed to ship the demo on Friday"}
                ],
                "action_items": [
                    {
                        "title": "Prepare release notes",
                        "employee_name": "demo_emp_001",
                        "deadline": "Friday",
                        "confidence": "high",
                        "evidence": "Nora will prepare the release notes by Friday",
                    }
                ],
            },
        },
        {
            "transcript": "DEMO DATA HR sync: the team agreed to review leave coverage weekly. Hala will own the review.",
            "analysis": {
                "summary": "DEMO DATA: HR sync summary",
                "decisions": [
                    {"description": "Review leave coverage weekly", "evidence": "agreed to review leave coverage weekly"}
                ],
                "action_items": [
                    {
                        "title": "Own weekly coverage review",
                        "employee_name": "demo_emp_004",
                        "deadline": None,
                        "confidence": "medium",
                        "evidence": "Hala will own the review",
                    }
                ],
            },
        },
    ]
    created = 0
    for sample in samples:
        repo.save_meeting(sample["transcript"], sample["analysis"])
        created += 1
    return {"meetings": created}


def seed_in_memory_demo_data() -> dict[str, int]:
    """Seed Agent 03's in-memory store in the *running* process (dev only).

    Skipped entirely when any complaint already exists so user-created cases
    are never overwritten. Repeat-safe within a process.
    """
    from app.agents.agent_03.schemas import Agent03Input
    from app.agents.agent_03.tools import get_store_size, submit_complaint

    if get_store_size() > 0:
        return {"complaints": 0}
    samples = [
        {"message": "DEMO DATA: my invoice was charged twice and I need a refund urgently.", "subject": "Duplicate charge", "channel": "email"},
        {"message": "DEMO DATA: there is a safety hazard near the server room door.", "subject": "Safety hazard", "channel": "web"},
        {"message": "DEMO DATA: the delivery arrived three days late and the box was damaged.", "subject": "Late delivery", "channel": "chat"},
    ]
    for payload in samples:
        submit_complaint(Agent03Input.model_validate(payload))
    return {"complaints": len(samples)}


def seed_all_demo_data(*, include_in_memory: bool = False) -> dict[str, Any]:
    """Seed all durable demo data; optionally also the in-memory complaint store."""
    _assert_development()
    from app.repositories.leave_repository import get_leave_repository

    result: dict[str, Any] = {}
    result["leave"] = seed_leave_demo_data(get_leave_repository())
    try:
        result["email"] = seed_email_demo_data()
    except Exception as exc:
        result["email_error"] = f"{exc.__class__.__name__}: {exc}"
    try:
        result["meeting"] = seed_meeting_demo_data()
    except Exception as exc:
        result["meeting_error"] = f"{exc.__class__.__name__}: {exc}"
    if include_in_memory:
        try:
            result["complaints"] = seed_in_memory_demo_data()
        except Exception as exc:
            result["complaints_error"] = f"{exc.__class__.__name__}: {exc}"
    return result


def reset_demo_data() -> dict[str, int]:
    """Delete only DEMO_DATA-owned rows, in FK-safe order. Development only."""
    _assert_development()
    from app.models.leave import (
        LeaveAppeal,
        LeaveAuditEvent,
        LeaveBalanceSummary,
        LeaveCancellationRequest,
        LeaveCompanyHoliday,
        LeaveCoverageRule,
        LeaveDecisionRecord,
        LeaveEmployee,
        LeaveIdempotency,
        LeaveLedger,
        LeaveOutbox,
        LeavePolicyVersion,
        LeaveRequest,
        LeaveTeam,
        LeaveType,
    )
    from app.repositories.leave_repository import get_leave_repository

    repo = get_leave_repository()
    removed: dict[str, int] = {}
    with repo.session_scope() as session:
        for model in (
            LeaveDecisionRecord,
            LeaveAppeal,
            LeaveCancellationRequest,
            LeaveAuditEvent,
            LeaveOutbox,
            LeaveLedger,
            LeaveRequest,
            LeaveCoverageRule,
            LeavePolicyVersion,
            LeaveCompanyHoliday,
            LeaveBalanceSummary,
            LeaveEmployee,
            LeaveTeam,
            LeaveType,
        ):
            rows = list(session.scalars(select(model)).all())
            deleted = 0
            for row in rows:
                source = getattr(row, "source_system", None)
                identifier = str(
                    getattr(row, "request_id", "")
                    or getattr(row, "employee_id", "")
                    or getattr(row, "team_id", "")
                    or getattr(row, "code", "")
                    or getattr(row, "id", "")
                )
                transcript = str(getattr(row, "transcript", ""))
                key = str(getattr(row, "idempotency_key", "") or getattr(row, "event_id", ""))
                if (
                    source == DEMO_SOURCE
                    or identifier.startswith("demo_")
                    or key.startswith("demo:")
                    or transcript.startswith("DEMO DATA")
                ):
                    session.delete(row)
                    deleted += 1
            if deleted:
                removed[model.__tablename__] = deleted

        for row in session.scalars(select(LeaveIdempotency)).all():
            if row.key.startswith("demo:"):
                session.delete(row)
                removed["leave_idempotency"] = removed.get("leave_idempotency", 0) + 1
        for row in session.scalars(select(__import__("app.models.leave", fromlist=["LeaveRuntimeConfig"]).LeaveRuntimeConfig)).all():
            if row.updated_by == DEMO_ACTOR and row.key.startswith("autonomy"):
                session.delete(row)
                removed["leave_runtime_config"] = removed.get("leave_runtime_config", 0) + 1
    return removed
