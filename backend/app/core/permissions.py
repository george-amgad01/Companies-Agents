"""Role/permission catalogue and a real, deny-by-default permission guard."""

from __future__ import annotations

from typing import Optional

from app.core.auth import AGENT_EXEC_ROLE, Principal
from app.core.exceptions import CompanyAgentError

# Permission codes used by Agent 02. The platform's other agents do not
# declare enforced permissions yet; this guard is scoped to protected ops.
P_LEAVE_SUBMIT = "leave:request:submit"
P_LEAVE_READ_SELF = "leave:request:read:self"
P_LEAVE_READ_ALL = "leave:request:read:all"
P_LEAVE_MODIFY_SELF = "leave:request:modify:self"
P_LEAVE_CANCEL_SELF = "leave:request:cancel:self"
P_LEAVE_BALANCE_SELF = "leave:balance:read:self"
P_LEAVE_BALANCE_ALL = "leave:balance:read:all"
P_LEAVE_TEAM_READ = "leave:team:read"
P_LEAVE_REVIEW_READ = "leave:review:read"
P_LEAVE_REVIEW_DECIDE = "leave:review:decide"
P_LEAVE_APPEAL_SUBMIT = "leave:appeal:submit"
P_LEAVE_APPEAL_REVIEW = "leave:appeal:review"
P_LEAVE_POLICY_CONFIGURE = "leave:policy:configure"
P_LEAVE_CONFLICT_CONFIGURE = "leave:config:conflict"
P_LEAVE_ENTITLEMENT_ADJUST = "leave:entitlement:adjust"
P_LEAVE_AUTONOMY_TOGGLE = "leave:autonomy:toggle"
P_LEAVE_OPS_READ = "leave:ops:read"
P_LEAVE_DECISION_EXECUTE = "leave:decision:execute"

_EMPLOYEE = frozenset(
    {
        P_LEAVE_SUBMIT,
        P_LEAVE_READ_SELF,
        P_LEAVE_MODIFY_SELF,
        P_LEAVE_CANCEL_SELF,
        P_LEAVE_BALANCE_SELF,
        P_LEAVE_APPEAL_SUBMIT,
    }
)
_MANAGER = _EMPLOYEE | frozenset(
    {P_LEAVE_TEAM_READ, P_LEAVE_REVIEW_READ, P_LEAVE_REVIEW_DECIDE, P_LEAVE_APPEAL_REVIEW}
)
_HR_OPERATOR = frozenset(
    {
        P_LEAVE_READ_ALL,
        P_LEAVE_BALANCE_ALL,
        P_LEAVE_TEAM_READ,
        P_LEAVE_REVIEW_READ,
        P_LEAVE_REVIEW_DECIDE,
        P_LEAVE_APPEAL_SUBMIT,
        P_LEAVE_APPEAL_REVIEW,
    }
)
_HR_ADMIN = (
    _HR_OPERATOR
    | _EMPLOYEE
    | frozenset(
        {
            P_LEAVE_POLICY_CONFIGURE,
            P_LEAVE_CONFLICT_CONFIGURE,
            P_LEAVE_ENTITLEMENT_ADJUST,
            P_LEAVE_AUTONOMY_TOGGLE,
            P_LEAVE_OPS_READ,
        }
    )
)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "employee": _EMPLOYEE,
    "manager": _MANAGER,
    "team_lead": _MANAGER,
    "hr_operator": _HR_OPERATOR,
    "hr_admin": _HR_ADMIN,
    "platform_admin": frozenset({P_LEAVE_OPS_READ}),
    # Internal execution identity is least-privilege and cannot be granted
    # from user input or by the LLM.
    AGENT_EXEC_ROLE: frozenset({P_LEAVE_DECISION_EXECUTE}),
}

# Operations that additionally require independent authorization.
INDEPENDENT_APPROVAL_PERMISSIONS = frozenset(
    {P_LEAVE_ENTITLEMENT_ADJUST, P_LEAVE_AUTONOMY_TOGGLE}
)


class AuthorizationError(CompanyAgentError):
    """Raised when a principal lacks permission for a protected operation."""

    def __init__(self, permission: str, message: Optional[str] = None) -> None:
        super().__init__(
            message=message or f"Permission denied: {permission}",
            code="permission_denied",
            status_code=403,
            details={"permission": permission},
        )


class PermissionGuard:
    """Deny-by-default authorization for Agent 02 operations."""

    def can(
        self,
        principal: Optional[Principal],
        permission: str,
        *,
        employee_id: Optional[str] = None,
        team_id: Optional[str] = None,
    ) -> bool:
        if principal is None:
            return False
        granted = ROLE_PERMISSIONS.get
        allowed: set[str] = set()
        # The internal execution identity can never be obtained from a request
        # token or from model output; only the server-created principal counts.
        if (
            AGENT_EXEC_ROLE in principal.roles
            and principal.source == "internal_execution_identity"
        ):
            allowed |= set(ROLE_PERMISSIONS[AGENT_EXEC_ROLE])
        for role in principal.roles:
            if role == AGENT_EXEC_ROLE:
                continue
            allowed = allowed | set(granted(role, frozenset()))
        if permission not in allowed:
            return False

        # Privileged protected operations require independent authorization.
        if permission in INDEPENDENT_APPROVAL_PERMISSIONS:
            approver = str(principal.claims.get("independent_approver", "")).strip()
            if not approver or approver == principal.actor_id:
                return False

        # Employee-level ownership checks.
        is_privileged = bool(
            {"hr_operator", "hr_admin"} & set(principal.roles)
        )
        if employee_id and not is_privileged:
            if principal.employee_id != employee_id:
                return False
        if team_id and not is_privileged and P_LEAVE_TEAM_READ not in allowed:
            if principal.team_id != team_id:
                return False
        return True

    def require(
        self,
        principal: Optional[Principal],
        permission: str,
        *,
        employee_id: Optional[str] = None,
        team_id: Optional[str] = None,
    ) -> None:
        if not self.can(principal, permission, employee_id=employee_id, team_id=team_id):
            raise AuthorizationError(permission)


def authorization_error_message(exc: Exception) -> str:
    """Return a safe denial message without exposing internal grant details."""
    if isinstance(exc, AuthorizationError):
        return exc.message
    return "Authorization failed"


permission_guard = PermissionGuard()
