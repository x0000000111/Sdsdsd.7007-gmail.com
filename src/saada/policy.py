"""Fail-closed policy primitives for SAADA.

This module evaluates action names only. It does not authenticate callers,
verify human approvals, or execute actions.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyDecision:
    """A deterministic allow/deny result with a machine-readable reason."""

    allowed: bool
    action: str
    reason: str


_LOCAL_ACTIONS = frozenset({
    "status.read",
    "audit.append",
    "task.create",
    "task.read",
    "task.transition",
    "task.plan",
})


def evaluate_action(action: str) -> PolicyDecision:
    """Allow only explicitly listed non-privileged local actions.

    Unknown actions, cloud changes, deployments, and data mutations are denied.
    Approval workflows are intentionally not inferred or bypassed here.
    """
    normalized = action.strip() if isinstance(action, str) else ""
    if not normalized:
        return PolicyDecision(False, "", "invalid_action")

    if normalized in _LOCAL_ACTIONS:
        return PolicyDecision(True, normalized, "explicitly_allowed")

    return PolicyDecision(False, normalized, "not_allowlisted")
