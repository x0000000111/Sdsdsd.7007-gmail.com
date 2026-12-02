"""Explicit human-approval gate for sensitive operations."""
from dataclasses import dataclass
from .approvals import ApprovalStore
from .policy import SENSITIVE_ACTIONS

@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str

class ApprovalGate:
    def __init__(self, store: ApprovalStore):
        self.store = store

    def authorize(self, *, role: str, reviewer_id: str, subject: str, action: str,
                  resource: str, approval_id: str | None = None) -> Decision:
        if action not in SENSITIVE_ACTIONS:
            return Decision(False, "action_not_in_sensitive_allowlist")
        if role != "security_reviewer":
            return Decision(False, "security_reviewer_role_required")
        if not isinstance(reviewer_id, str) or not reviewer_id.strip():
            return Decision(False, "verified_reviewer_identity_required")
        if not approval_id:
            return Decision(False, "explicit_approval_required")
        allowed = self.store.consume(
            approval_id, subject=subject, action=action, resource=resource,
            approved_by=reviewer_id,
        )
        return Decision(allowed, "approved_and_consumed" if allowed
                        else "approval_invalid_expired_or_already_used")
