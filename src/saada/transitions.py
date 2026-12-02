"""Pure, fail-closed task state transition rules.

This module has no database, network, or identity side effects. Repository
mutations must call it only after verified identity and active membership.
"""

TASK_STATES = frozenset({
    "queued", "running", "blocked", "succeeded", "failed", "cancelled",
})

_ALLOWED_TRANSITIONS = {
    "queued": frozenset({"running", "cancelled"}),
    "running": frozenset({"blocked", "succeeded", "failed", "cancelled"}),
    "blocked": frozenset({"queued", "running", "cancelled"}),
    "succeeded": frozenset(),
    "failed": frozenset(),
    "cancelled": frozenset(),
}


class InvalidTaskTransition(ValueError):
    """The requested state change is not part of the task state graph."""


def allowed_transitions(current_state):
    """Return an immutable set of legal next states; invalid input fails closed."""
    if not isinstance(current_state, str) or current_state not in TASK_STATES:
        raise InvalidTaskTransition("invalid_current_state")
    return _ALLOWED_TRANSITIONS[current_state]


def validate_transition(current_state, next_state):
    """Validate a transition and return the accepted next state."""
    if not isinstance(next_state, str) or next_state not in TASK_STATES:
        raise InvalidTaskTransition("invalid_next_state")
    if next_state not in allowed_transitions(current_state):
        raise InvalidTaskTransition("transition_not_allowed")
    return next_state
