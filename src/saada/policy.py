"""Fail-closed role and action policy."""

ROLE_ACTIONS = {
    "reader": frozenset({"status", "list_tasks", "get_task", "inspect"}),
    "operator": frozenset({
        "status", "list_tasks", "get_task", "inspect",
        "create_task", "transition_task",
    }),
    "security_reviewer": frozenset({
        "status", "list_tasks", "get_task", "inspect", "review_security",
    }),
    "tenant_admin": frozenset({
        "status", "list_tasks", "get_task", "inspect",
        "create_task", "transition_task", "manage_memberships",
    }),
}

SENSITIVE_ACTIONS = frozenset({
    "deploy", "change_iam", "change_billing", "delete_data", "external_write",
})


def is_allowed(role: str, action: str) -> bool:
    """Return true only for an explicitly enumerated role/action pair."""
    if not isinstance(role, str) or not isinstance(action, str):
        return False
    return action in ROLE_ACTIONS.get(role, frozenset())
