"""Enforceable authentication for protected platform endpoints.

The platform foundation has no identity provider of its own. This module
provides a fail-closed contract:

* ``production``  — verifies bearer tokens using either JWKS/RS* (when
  ``AUTH_JWKS_URL`` is configured) or a configured shared HS256 secret
  (``AUTH_JWT_SECRET``). Signature, expiry, issuer, audience, and not-before
  are verified. Unknown claims are ignored. No implicit fallback to the
  Flask secret is used.
* ``development`` — explicit ``X-Dev-*`` headers, valid only when
  ``AUTH_MODE=development``. Never valid in production.

Only Agent 02 endpoints and Agent 02 task submissions call this module;
other agents keep their existing open behaviour for backwards compatibility.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

import jwt

from app.config.settings import get_settings
from app.core.exceptions import CompanyAgentError
from app.core.logging import get_logger

logger = get_logger(__name__)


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
    issuer: Optional[str] = None,
    audience: Optional[str] = None,
) -> str:
    """Issue a signed HS256 token for local/dev/test use.

    Production identities are issued by the external IdP, never by this app.
    """
    settings = get_settings()
    key = secret or settings.auth.jwt_secret or settings.secret_key
    payload: dict[str, Any] = {
        "sub": actor_id,
        "actor_id": actor_id,
        "roles": sorted(set(roles)),
        "employee_id": employee_id,
        "team_id": team_id,
        "tenant_id": tenant_id,
        "iat": int(time.time()),
        "exp": int(time.time()) + ttl_seconds,
    }
    if issuer:
        payload["iss"] = issuer
    if audience:
        payload["aud"] = audience
    return jwt.encode(payload, key, algorithm="HS256")


_jwks_client: Optional[Any] = None


def _jwks_signing_key(token: str) -> Any:
    """Resolve a signing key from the configured JWKS endpoint (cached)."""
    global _jwks_client
    settings = get_settings()
    url = settings.auth.jwks_url
    if not url:
        raise AuthenticationError("JWKS URL is not configured")
    if _jwks_client is None:
        try:
            _jwks_client = jwt.PyJWKClient(url, cache_keys=True, lifespan=300)
        except Exception as exc:  # fail closed
            logger.warning("Could not initialize JWKS client: %s", exc.__class__.__name__)
            raise AuthenticationError("JWKS client unavailable") from exc
    try:
        return _jwks_client.get_signing_key_from_jwt(token).key
    except Exception as exc:
        try:
            _jwks_client = jwt.PyJWKClient(url, cache_keys=True, lifespan=300)
            return _jwks_client.get_signing_key_from_jwt(token).key
        except Exception as exc2:
            logger.warning("JWKS key lookup failed: %s", exc2.__class__.__name__)
            raise AuthenticationError("Token signing key unavailable") from exc2


def _algorithms() -> list[str]:
    settings = get_settings()
    return [a.strip() for a in settings.auth.algorithms.split(",") if a.strip()] or ["HS256"]


def _verify_token(token: str) -> dict[str, Any]:
    """Verify signature and standard claims; return validated claims only."""
    settings = get_settings()
    auth = settings.auth
    algorithms = _algorithms()
    options = {"require": ["exp"]}
    verify_kwargs: dict[str, Any] = {
        "algorithms": algorithms,
        "options": options,
        "leeway": auth.clock_skew_seconds,
    }
    if auth.issuer:
        verify_kwargs["issuer"] = auth.issuer
    if auth.audience:
        verify_kwargs["audience"] = auth.audience

    if auth.jwks_url:
        key = _jwks_signing_key(token)
    elif auth.jwt_secret:
        key = auth.jwt_secret
    else:
        raise AuthenticationError(
            "Production authentication is not configured "
            "(set AUTH_JWKS_URL or AUTH_JWT_SECRET)"
        )

    try:
        payload = jwt.decode(token, key, **verify_kwargs)
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Bearer token expired") from exc
    except jwt.ImmatureSignatureError as exc:
        raise AuthenticationError("Bearer token not yet valid") from exc
    except jwt.InvalidIssuerError as exc:
        raise AuthenticationError("Invalid token issuer") from exc
    except jwt.InvalidAudienceError as exc:
        raise AuthenticationError("Invalid token audience") from exc
    except jwt.InvalidAlgorithmError as exc:
        raise AuthenticationError("Invalid token signing algorithm") from exc
    except jwt.InvalidSignatureError as exc:
        raise AuthenticationError("Invalid bearer token signature") from exc
    except jwt.PyJWTError as exc:
        logger.warning("Token verification failed: %s", exc.__class__.__name__)
        raise AuthenticationError("Invalid bearer token") from exc

    if not isinstance(payload, dict):
        raise AuthenticationError("Invalid bearer token payload")
    actor = payload.get("sub") or payload.get("actor_id")
    if not actor:
        raise AuthenticationError("Bearer token has no subject")
    return payload


def _roles_from_claims(payload: dict[str, Any]) -> frozenset[str]:
    roles = payload.get("roles")
    if roles is None:
        realm = payload.get("realm_access")
        if isinstance(realm, dict):
            roles = realm.get("roles")
    if isinstance(roles, list):
        return frozenset(str(r) for r in roles if r)
    if isinstance(roles, str):
        return frozenset(r.strip() for r in roles.split(",") if r.strip())
    return frozenset()


def get_principal(headers: Mapping[str, str], *, required: bool = True) -> Optional[Principal]:
    """Resolve an authenticated principal from request headers."""
    mode = get_settings().auth.mode.strip().lower()
    if mode not in {"development", "production"}:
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
        payload = _verify_token(token)
        return Principal(
            actor_id=str(payload.get("sub") or payload.get("actor_id")),
            roles=_roles_from_claims(payload),
            employee_id=payload.get("employee_id"),
            team_id=payload.get("team_id"),
            tenant_id=payload.get("tenant_id"),
            source="verified_bearer_token",
            claims={
                k: v
                for k, v in payload.items()
                if k not in {"roles", "exp", "iat", "nbf", "aud", "iss"}
            },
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
        claims={
            "independent_approver": str(
                headers.get("X-Dev-Independent-Approver", "")
            ).strip()
            or None
        },
    )
