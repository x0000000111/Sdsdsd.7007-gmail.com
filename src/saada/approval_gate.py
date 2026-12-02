"""Explicit human-approval gate; reviewer identity is always token-verified."""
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

    def authorize(self, *, reviewer_token: str, subject: str, action: str,
                  resource: str, approval_id: str | None = None) -> Decision:
        if action not in SENSITIVE_ACTIONS:
            return Decision(False, "action_not_in_sensitive_allowlist")
        if not approval_id:
            return Decision(False, "explicit_approval_required")
        allowed = self.store.consume(
            approval_id, subject=subject, action=action, resource=resource,
            reviewer_token=reviewer_token,
        )
        return Decision(allowed, "approved_and_consumed" if allowed
                        else "approval_invalid_expired_or_reviewer_unverified")
