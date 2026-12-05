"""Fail-closed human approval gate backed by a trusted identity verifier."""
from dataclasses import dataclass
from .policy import SENSITIVE_ACTIONS


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


class ApprovalGate:
    def __init__(self, store, reviewer_verifier):
        if store is None or not callable(reviewer_verifier):
            raise ValueError("approval_store_and_trusted_reviewer_verifier_required")
        self.store = store
        self._reviewer_verifier = reviewer_verifier

    def _verified_reviewer(self, reviewer_id, role):
        if role != "security_reviewer":
            return False
        if not isinstance(reviewer_id, str) or not reviewer_id.strip():
            return False
        try:
            return self._reviewer_verifier(reviewer_id.strip(), role) is True
        except Exception:
            return False

    def issue(self, *, role, reviewer_id, subject, action, resource, expires_at):
        """Issue an approval only after a trusted reviewer identity check."""
        if not isinstance(action, str) or action not in SENSITIVE_ACTIONS:
            raise PermissionError("action_not_in_sensitive_allowlist")
        if not self._verified_reviewer(reviewer_id, role):
            raise PermissionError("reviewer_identity_not_verified")
        return self.store.issue(
            subject=subject, action=action, resource=resource,
            approved_by=reviewer_id.strip(), expires_at=expires_at,
        )

    def authorize(self, *, role, reviewer_id, subject, action, resource, approval_id=None):
        if not isinstance(action, str) or action not in SENSITIVE_ACTIONS:
            return Decision(False, "action_not_in_sensitive_allowlist")
        if not self._verified_reviewer(reviewer_id, role):
            return Decision(False, "reviewer_identity_not_verified")
        if not isinstance(approval_id, str) or not approval_id.strip():
            return Decision(False, "explicit_approval_required")
        try:
            allowed = self.store.consume(
                approval_id, subject=subject, action=action, resource=resource,
                approved_by=reviewer_id.strip(),
            )
        except Exception:
            return Decision(False, "approval_store_unavailable")
        return Decision(allowed, "approved_and_consumed" if allowed
                        else "approval_invalid_expired_or_already_used")
