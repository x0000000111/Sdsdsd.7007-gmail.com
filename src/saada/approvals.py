"""One-time, in-memory approval records for sensitive SAADA actions.

This module records decisions only. It does not authenticate identities,
persist approvals, or execute the approved action. Callers must authenticate
actors and persist records securely before using this in a real service.
"""

from dataclasses import dataclass, replace
from datetime import datetime


@dataclass(frozen=True)
class ApprovalRequest:
    """A bounded approval request bound to one action and resource."""

    request_id: str
    requester_id: str
    action: str
    resource_id: str
    expires_at: str
    status: str = "pending"
    approver_id: str = ""
    decided_at: str = ""
    consumed_at: str = ""


def _timestamp(value: str, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field} must include a UTC offset")
    return parsed


def create_approval_request(
    *,
    request_id: str,
    requester_id: str,
    action: str,
    resource_id: str,
    expires_at: str,
    now: str,
) -> ApprovalRequest:
    """Create a pending request with a bounded future expiry."""
    fields = {
        "request_id": request_id,
        "requester_id": requester_id,
        "action": action,
        "resource_id": resource_id,
    }
    for name, value in fields.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")
        if len(value) > 200:
            raise ValueError(f"{name} exceeds 200 characters")

    current = _timestamp(now, "now")
    expiry = _timestamp(expires_at, "expires_at")
    if expiry <= current:
        raise ValueError("expires_at must be later than now")
    if (expiry - current).total_seconds() > 7 * 24 * 60 * 60:
        raise ValueError("approval expiry cannot exceed seven days")

    return ApprovalRequest(
        request_id=request_id.strip(),
        requester_id=requester_id.strip(),
        action=action.strip(),
        resource_id=resource_id.strip(),
        expires_at=expires_at.strip(),
    )


def decide_approval(
    request: ApprovalRequest,
    *,
    approver_id: str,
    decision: str,
    decided_at: str,
    now: str,
) -> ApprovalRequest:
    """Approve or reject once; requester cannot approve their own request."""
    if not isinstance(request, ApprovalRequest):
        raise TypeError("request must be an ApprovalRequest")
    if request.status != "pending":
        raise ValueError("only pending requests can be decided")
    if not isinstance(approver_id, str) or not approver_id.strip():
        raise ValueError("approver_id must be a non-empty string")
    approver = approver_id.strip()
    if approver == request.requester_id:
        raise ValueError("requester cannot approve their own request")
    if not isinstance(decision, str) or decision not in {"approved", "rejected"}:
        raise ValueError("decision must be approved or rejected")

    current = _timestamp(now, "now")
    decided = _timestamp(decided_at, "decided_at")
    expiry = _timestamp(request.expires_at, "expires_at")
    if current >= expiry:
        raise ValueError("approval request has expired")
    if decided > current:
        raise ValueError("decided_at cannot be in the future")

    return replace(
        request,
        status=decision,
        approver_id=approver,
        decided_at=decided_at.strip(),
    )


def consume_approval(
    request: ApprovalRequest,
    *,
    action: str,
    resource_id: str,
    consumed_at: str,
    now: str,
) -> ApprovalRequest:
    """Consume an approved request exactly once for its bound action/resource."""
    if not isinstance(request, ApprovalRequest):
        raise TypeError("request must be an ApprovalRequest")
    if request.status != "approved":
        raise ValueError("request is not approved or was already consumed")
    if action != request.action or resource_id != request.resource_id:
        raise ValueError("approval does not match the requested action and resource")

    current = _timestamp(now, "now")
    consumed = _timestamp(consumed_at, "consumed_at")
    expiry = _timestamp(request.expires_at, "expires_at")
    if current >= expiry:
        raise ValueError("approval request has expired")
    if consumed > current:
        raise ValueError("consumed_at cannot be in the future")
    decided = _timestamp(request.decided_at, "decided_at")
    if consumed < decided:
        raise ValueError("consumed_at cannot precede the approval decision")

    return replace(request, status="consumed", consumed_at=consumed_at.strip())
