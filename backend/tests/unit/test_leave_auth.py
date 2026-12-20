"""Authentication and authorization tests for protected leave operations."""

import pytest

from app.core.auth import (
    AGENT_EXEC_ACTOR_ID,
    AuthenticationError,
    Principal,
    execution_principal,
    get_principal,
    issue_token,
)
from app.core.exceptions import CompanyAgentError
from app.core.permissions import (
    P_LEAVE_AUTONOMY_TOGGLE,
    P_LEAVE_DECISION_EXECUTE,
    P_LEAVE_POLICY_CONFIGURE,
    P_LEAVE_READ_SELF,
    P_LEAVE_SUBMIT,
    PermissionGuard,
)


def test_development_identity_required(monkeypatch):
    from app.config.settings import get_settings

    monkeypatch.setenv("AUTH_MODE", "development")
    get_settings.cache_clear()
    with pytest.raises(AuthenticationError):
        get_principal({}, required=True)
    principal = get_principal(
        {
            "X-Dev-Actor": "emp-1",
            "X-Dev-Roles": "employee",
            "X-Dev-Employee": "emp-1",
        }
    )
    assert principal.employee_id == "emp-1"
    get_settings.cache_clear()


def test_production_rejects_dev_headers_and_unsigned_identity(monkeypatch):
    from app.config.settings import get_settings

    monkeypatch.setenv("AUTH_MODE", "production")
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    get_settings.cache_clear()
    try:
        with pytest.raises(AuthenticationError):
            get_principal({"X-Dev-Actor": "emp-1"})
        with pytest.raises(AuthenticationError):
            get_principal({"Authorization": "Bearer not-a-token"})
    finally:
        get_settings.cache_clear()


def test_signed_token_is_accepted_in_production(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "production")
    monkeypatch.setenv("SECRET_KEY", "test-secret")
    from app.config.settings import get_settings

    get_settings.cache_clear()
    token = issue_token(
        "emp-9",
        ["employee"],
        employee_id="emp-9",
        secret="test-secret",
    )
    principal = get_principal({"Authorization": f"Bearer {token}"})
    assert principal.actor_id == "emp-9"
    assert principal.source == "signed_bearer_token"
    get_settings.cache_clear()


def test_employee_cannot_read_other_employee():
    guard = PermissionGuard()
    employee = Principal(
        actor_id="emp-1", roles=frozenset({"employee"}), employee_id="emp-1", source="test"
    )
    assert guard.can(employee, P_LEAVE_READ_SELF, employee_id="emp-1")
    assert not guard.can(employee, P_LEAVE_READ_SELF, employee_id="emp-2")


def test_employee_cannot_configure_policy_or_toggle_autonomy():
    guard = PermissionGuard()
    employee = Principal(actor_id="emp-1", roles=frozenset({"employee"}), source="test")
    assert not guard.can(employee, P_LEAVE_POLICY_CONFIGURE)
    assert not guard.can(employee, P_LEAVE_AUTONOMY_TOGGLE)


def test_privileged_operations_require_independent_approver():
    guard = PermissionGuard()
    admin = Principal(
        actor_id="admin-1", roles=frozenset({"hr_admin"}), source="test"
    )
    assert not guard.can(admin, P_LEAVE_AUTONOMY_TOGGLE)
    approved = Principal(
        actor_id="admin-1",
        roles=frozenset({"hr_admin"}),
        source="test",
        claims={"independent_approver": "hr-2"},
    )
    assert guard.can(approved, P_LEAVE_AUTONOMY_TOGGLE)


def test_llm_cannot_forge_execution_identity():
    guard = PermissionGuard()
    forged = Principal(
        actor_id="model-output",
        roles=frozenset({"agent_executor"}),
        source="llm_output",
    )
    assert not guard.can(forged, P_LEAVE_DECISION_EXECUTE)
    assert guard.can(execution_principal(), P_LEAVE_DECISION_EXECUTE)
    assert execution_principal().actor_id == AGENT_EXEC_ACTOR_ID
