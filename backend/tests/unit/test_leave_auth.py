"""Authentication and authorization tests for protected leave operations."""

import time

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


def test_production_fails_closed_without_verification_config(monkeypatch):
    from app.config.settings import get_settings

    monkeypatch.setenv("AUTH_MODE", "production")
    monkeypatch.delenv("AUTH_JWT_SECRET", raising=False)
    monkeypatch.delenv("AUTH_JWKS_URL", raising=False)
    get_settings.cache_clear()
    try:
        with pytest.raises(AuthenticationError, match="not configured"):
            get_principal({"Authorization": "Bearer anything"})
    finally:
        get_settings.cache_clear()


def test_production_rejects_dev_headers_and_unsigned_identity(monkeypatch):
    from app.config.settings import get_settings

    monkeypatch.setenv("AUTH_MODE", "production")
    monkeypatch.setenv("AUTH_JWT_SECRET", "test-secret")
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
    monkeypatch.setenv("AUTH_JWT_SECRET", "test-secret")
    monkeypatch.setenv("AUTH_ISSUER", "test-issuer")
    monkeypatch.setenv("AUTH_AUDIENCE", "test-audience")
    from app.config.settings import get_settings

    get_settings.cache_clear()
    token = issue_token(
        "emp-9",
        ["employee"],
        employee_id="emp-9",
        secret="test-secret",
        issuer="test-issuer",
        audience="test-audience",
    )
    principal = get_principal({"Authorization": f"Bearer {token}"})
    assert principal.actor_id == "emp-9"
    assert principal.source == "verified_bearer_token"
    get_settings.cache_clear()


def test_token_claim_validation(monkeypatch):
    """Wrong signature, issuer, audience and expired tokens are rejected."""
    import jwt

    from app.config.settings import get_settings

    monkeypatch.setenv("AUTH_MODE", "production")
    monkeypatch.setenv("AUTH_JWT_SECRET", "test-secret")
    monkeypatch.setenv("AUTH_ISSUER", "expected-issuer")
    monkeypatch.setenv("AUTH_AUDIENCE", "expected-audience")
    get_settings.cache_clear()
    try:
        now = int(time.time())
        good = {
            "sub": "emp-1",
            "roles": ["employee"],
            "iss": "expected-issuer",
            "aud": "expected-audience",
            "iat": now,
            "exp": now + 60,
        }
        ok = jwt.encode(good, "test-secret", algorithm="HS256")
        assert get_principal({"Authorization": f"Bearer {ok}"}).actor_id == "emp-1"

        for bad in (
            {**good, "iss": "other-issuer"},
            {**good, "aud": "other-audience"},
            {**good, "exp": now - 3600},
            {**good, "nbf": now + 60},
            {**good, "sub": ""},
        ):
            bad_token = jwt.encode(bad, "test-secret", algorithm="HS256")
            with pytest.raises(AuthenticationError):
                get_principal({"Authorization": f"Bearer {bad_token}"})

        wrong_key = jwt.encode(good, "wrong-secret", algorithm="HS256")
        with pytest.raises(AuthenticationError):
            get_principal({"Authorization": f"Bearer {wrong_key}"})
    finally:
        get_settings.cache_clear()


def test_production_startup_fails_closed_without_auth_config(monkeypatch):
    from app.config.settings import get_settings

    monkeypatch.setenv("AUTH_MODE", "production")
    monkeypatch.setenv("FLASK_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "a-real-secret-for-tests")
    monkeypatch.delenv("AUTH_JWT_SECRET", raising=False)
    monkeypatch.delenv("AUTH_JWKS_URL", raising=False)
    get_settings.cache_clear()
    try:
        from app import create_app

        with pytest.raises(RuntimeError, match="authentication"):
            create_app()
    finally:
        get_settings.cache_clear()


def test_jwks_path_is_configurable_without_live_provider(monkeypatch):
    """A JWKS endpoint is accepted as a verifier config; no live IdP needed."""
    from app.config.settings import get_settings

    monkeypatch.setenv("AUTH_MODE", "production")
    monkeypatch.setenv("AUTH_JWKS_URL", "https://idp.example.test/.well-known/jwks.json")
    monkeypatch.setenv("AUTH_ALGORITHMS", "RS256")
    monkeypatch.delenv("AUTH_JWT_SECRET", raising=False)
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.auth.jwks_url.endswith("jwks.json")
        assert settings.auth.algorithms == "RS256"
    finally:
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
