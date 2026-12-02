"""Privacy-preserving aggregate task statistics.

This module accepts already-authorized, tenant-scoped task rows. It does not
query storage, resolve identity, or accept tenant selection from callers.
Only allowlisted state and priority fields are inspected; identifiers and
free-text fields are never returned.
"""

from collections import Counter
from collections.abc import Iterable, Mapping

TASK_STATES = ("queued", "running", "blocked", "succeeded", "failed", "cancelled")
TASK_PRIORITIES = ("low", "normal", "high")
_TERMINAL_STATES = frozenset(("succeeded", "failed", "cancelled"))


def summarize_tasks(tasks: Iterable[Mapping]) -> dict:
    """Return aggregate counts for a pre-authorized tenant-scoped task set.

    Invalid records fail closed rather than being silently omitted. Unknown
    fields are ignored and never copied into the result.
    """
    if isinstance(tasks, (str, bytes, Mapping)) or not isinstance(tasks, Iterable):
        raise ValueError("tasks_must_be_iterable_of_records")

    states = Counter()
    priorities = Counter()
    total = 0

    for task in tasks:
        if not isinstance(task, Mapping):
            raise ValueError("task_record_must_be_mapping")
        state = task.get("state")
        priority = task.get("priority", "normal")
        if state not in TASK_STATES:
            raise ValueError("invalid_task_state")
        if priority not in TASK_PRIORITIES:
            raise ValueError("invalid_task_priority")
        states[state] += 1
        priorities[priority] += 1
        total += 1

    terminal = sum(states[state] for state in _TERMINAL_STATES)
    succeeded = states["succeeded"]
    success_rate = round((succeeded / terminal) * 100, 2) if terminal else 0.0

    return {
        "total": total,
        "by_state": {state: states[state] for state in TASK_STATES},
        "by_priority": {priority: priorities[priority] for priority in TASK_PRIORITIES},
        "active": total - terminal,
        "terminal": terminal,
        "succeeded": succeeded,
        "success_rate_percent": success_rate,
        "success_rate_denominator": "terminal_tasks",
    }
