"""Minimal, enforceable authentication for protected platform endpoints.

The platform foundation has no identity provider. This module supplies the
smallest compatible contract:

* ``production``  — HMAC-signed bearer tokens issued by the deployment's
  identity layer using ``SECRET_KEY``. Unsigned/unverifiable identity is
  rejected (fail closed).
* ``development`` — explicit ``X-Dev-Actor`` headers, usable only when
  ``AUTH_MODE=development``. These are never valid in production.

The rest of the platform (agents 01, 03, 04, 05, 06) stays open for backwards
compatibility; only Agent 02 endpoints and Agent 02 task submissions call this
module.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

from app.config.settings import get_settings
from app.core.exceptions import CompanyAgentError


class AuthenticationError(CompanyAgentError):
    """Raised when an authenticated principal cannot be established."""

    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(
            message=message,
            code="authentication_required",
            status_code=401,
            details={},
        )


@dataclass(frozen=True)
class Principal:
    actor_id: str
    roles: frozenset[str] = field(default_factory=frozenset)
    employee_id: Optional[str] = None
    team_id: Optional[str] = None
    tenant_id: Optional[str] = None
    source: str = "token"
    claims: dict[str, Any] = field(default_factory=dict)

    def to_context(self) -> dict[str, Any]:
        return {
            "actor": self.actor_id,
            "actor_id": self.actor_id,
            "roles": sorted(self.roles),
            "employee_id": self.employee_id,
            "team_id": self.team_id,
            "tenant_id": self.tenant_id,
            "principal_source": self.source,
        }


# Internal, non-forgeable execution identity. Never derived from input or LLM.
AGENT_EXEC_ACTOR_ID = "agent_02_exec"
AGENT_EXEC_ROLE = "agent_executor"


def execution_principal() -> Principal:
    """Return the internal Agent 02 execution principal (server-side only)."""
    return Principal(
        actor_id=AGENT_EXEC_ACTOR_ID,
        roles=frozenset({AGENT_EXEC_ROLE}),
        source="internal_execution_identity",
    )


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def issue_token(
    actor_id: str,
    roles: list[str],
    *,
    employee_id: Optional[str] = None,
    team_id: Optional[str] = None,
    tenant_id: Optional[str] = None,
    ttl_seconds: int = 3600,
    secret: Optional[str] = None,
) -> str:
    """Issue a signed development/test token using the configured secret."""
    key = (secret or get_settings().secret_key).encode("utf-8")
    payload = {
        "actor_id": actor_id,
        "roles": sorted(set(roles)),
        "employee_id": employee_id,
        "team_id": team_id,
        "tenant_id": tenant_id,
        "exp": int(time.time()) + ttl_seconds,
    }
    body = _b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = _b64encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{signature}"


def _verify_token(token: str, secret: str) -> dict[str, Any]:
    try:
        body, signature = token.split(".", 1)
    except ValueError as exc:
        raise AuthenticationError("Malformed bearer token") from exc
    expected = _b64encode(
        hmac.new(secret.encode("utf-8"), body.encode("ascii"), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(signature, expected):
        raise AuthenticationError("Invalid bearer token signature")
    try:
        payload = json.loads(_b64decode(body).decode("utf-8"))
    except Exception as exc:
        raise AuthenticationError("Invalid bearer token payload") from exc
    if not isinstance(payload, dict):
        raise AuthenticationError("Invalid bearer token payload")
    if int(payload.get("exp", 0)) <= int(time.time()):
        raise AuthenticationError("Bearer token expired")
    if not payload.get("actor_id"):
        raise AuthenticationError("Bearer token has no actor")
    return payload


def get_principal(headers: Mapping[str, str], *, required: bool = True) -> Optional[Principal]:
    """Resolve an authenticated principal from request headers.

    Raises ``AuthenticationError`` when required and identity cannot be
    verified, or when development-only identity is presented in production.
    """
    mode = get_settings().auth.mode.strip().lower()
    if mode not in {"development", "production"}:
        # Unknown mode is never treated as open.
        raise AuthenticationError("Authentication mode is not configured")

    if mode == "production":
        if any(name.lower().startswith("x-dev-") for name in headers):
            raise AuthenticationError("Development identity is disabled in production")
        authorization = str(headers.get("Authorization", ""))
        if not authorization.lower().startswith("bearer "):
            if required:
                raise AuthenticationError("Bearer token required")
            return None
        token = authorization.split(" ", 1)[1].strip()
        payload = _verify_token(token, get_settings().secret_key)
        return Principal(
            actor_id=str(payload["actor_id"]),
            roles=frozenset(str(r) for r in payload.get("roles", [])),
            employee_id=payload.get("employee_id"),
            team_id=payload.get("team_id"),
            tenant_id=payload.get("tenant_id"),
            source="signed_bearer_token",
            claims={k: v for k, v in payload.items() if k not in {"roles", "exp"}},
        )

    # Development mode: explicit identity headers only; no implicit identity.
    actor = str(headers.get("X-Dev-Actor", "")).strip()
    if not actor:
        if required:
            raise AuthenticationError(
                "Authentication required (AUTH_MODE=development: send X-Dev-Actor)"
            )
        return None
    roles_raw = str(headers.get("X-Dev-Roles", "employee"))
    roles = frozenset(r.strip() for r in roles_raw.split(",") if r.strip())
    return Principal(
        actor_id=actor,
        roles=roles or frozenset({"employee"}),
        employee_id=str(headers.get("X-Dev-Employee", "")).strip() or None,
        team_id=str(headers.get("X-Dev-Team", "")).strip() or None,
        tenant_id=str(headers.get("X-Dev-Tenant", "")).strip() or None,
        source="development_header",
    )
