"""Fail-closed adapter for trusted active tenant membership lookup.

The lookup callable must query an authoritative membership store using only the
verified identity subject. It must not accept tenant IDs or roles from request
data. Database bootstrap/RLS implementation remains a separate reviewed step.
"""
from uuid import UUID


_ALLOWED_ROLES = {"reader", "operator", "security_reviewer", "tenant_admin"}


class MembershipResolutionError(RuntimeError):
    """No unambiguous active tenant membership is available."""


class ActiveMembershipResolver:
    """Validate a trusted membership lookup result and fail closed.

    lookup_active(subject_id) must return an iterable of authoritative records
    with tenant_id, subject_id, role, and active fields. Exactly one active
    membership is accepted. Multiple memberships are denied until a trusted
    tenant-selection mechanism is designed and authenticated.
    """

    def __init__(self, lookup_active):
        if not callable(lookup_active):
            raise ValueError("membership_lookup_required")
        self._lookup_active = lookup_active

    def resolve(self, verified_claims):
        if not isinstance(verified_claims, dict):
            raise MembershipResolutionError("verified_claims_required")
        subject = verified_claims.get("sub")
        if not isinstance(subject, str) or not subject.strip() or len(subject) > 256:
            raise MembershipResolutionError("verified_subject_invalid")

        try:
            records = self._lookup_active(subject)
            memberships = list(records)
        except Exception as exc:
            raise MembershipResolutionError("membership_lookup_failed") from exc

        active = []
        for record in memberships:
            if not isinstance(record, dict):
                raise MembershipResolutionError("membership_record_invalid")
            if record.get("subject_id") != subject:
                raise MembershipResolutionError("membership_subject_mismatch")
            if record.get("active") is True:
                active.append(record)

        if len(active) != 1:
            raise MembershipResolutionError("active_membership_not_unambiguous")

        membership = active[0]
        try:
            tenant_id = str(UUID(str(membership.get("tenant_id"))))
        except (TypeError, ValueError, AttributeError) as exc:
            raise MembershipResolutionError("membership_tenant_invalid") from exc

        role = membership.get("role")
        if not isinstance(role, str) or role not in _ALLOWED_ROLES:
            raise MembershipResolutionError("membership_role_invalid")

        return {
            "tenant_id": tenant_id,
            "subject_id": subject,
            "role": role,
        }
