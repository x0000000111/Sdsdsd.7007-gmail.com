"""In-memory task lifecycle primitives for the SAADA coordinator.

This module is deliberately deterministic and performs no persistence, network,
cloud, model, or filesystem operations.
"""

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any


class TaskState(str, Enum):
    """Supported lifecycle states for a task."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Task:
    """A minimal task record with bounded, non-sensitive descriptive fields."""

    task_id: str
    title: str
    description: str
    state: TaskState
    priority: int


_ALLOWED_TRANSITIONS = {
    TaskState.PENDING: {TaskState.IN_PROGRESS, TaskState.CANCELLED},
    TaskState.IN_PROGRESS: {
        TaskState.BLOCKED, TaskState.COMPLETED, TaskState.CANCELLED
    },
    TaskState.BLOCKED: {TaskState.IN_PROGRESS, TaskState.CANCELLED},
    TaskState.COMPLETED: set(),
    TaskState.CANCELLED: set(),
}


def create_task(
    *, task_id: str, title: str, description: str = "", priority: int = 3
) -> Task:
    """Create a validated pending task; callers own storage and identity."""
    for field, value, limit in (
        ("task_id", task_id, 100),
        ("title", title, 200),
        ("description", description, 2000),
    ):
        if not isinstance(value, str) or (field != "description" and not value.strip()):
            raise ValueError(f"{field} must be a valid string")
        if len(value) > limit:
            raise ValueError(f"{field} exceeds {limit} characters")

    if isinstance(priority, bool) or not isinstance(priority, int) or priority not in range(1, 6):
        raise ValueError("priority must be an integer from 1 to 5")

    return Task(
        task_id=task_id.strip(),
        title=title.strip(),
        description=description.strip(),
        state=TaskState.PENDING,
        priority=priority,
    )


def transition_task(task: Task, target: TaskState) -> Task:
    """Return a new task in target state, rejecting invalid transitions."""
    if not isinstance(task, Task):
        raise TypeError("task must be a Task")
    if not isinstance(task.state, TaskState):
        raise ValueError("task has an invalid current state")
    try:
        next_state = target if isinstance(target, TaskState) else TaskState(target)
    except (TypeError, ValueError) as exc:
        raise ValueError("target is not a supported task state") from exc

    if next_state not in _ALLOWED_TRANSITIONS[task.state]:
        raise ValueError(
            f"transition from {task.state.value} to {next_state.value} is not allowed"
        )

    return Task(
        task_id=task.task_id,
        title=task.title,
        description=task.description,
        state=next_state,
        priority=task.priority,
    )


def task_payload(task: Task) -> dict[str, Any]:
    """Return a JSON-compatible representation with a string state."""
    payload = asdict(task)
    payload["state"] = task.state.value
    return payload


def prioritize_tasks(tasks: list[Task]) -> list[Task]:
    """Order actionable tasks first, highest priority first, preserving ties.

    Completed and cancelled tasks are placed after actionable tasks. The
    function does not mutate the caller's list or alter task records.
    """
    if not isinstance(tasks, list):
        raise TypeError("tasks must be a list")
    for task in tasks:
        if not isinstance(task, Task):
            raise TypeError("every item must be a Task")
        if not isinstance(task.state, TaskState):
            raise ValueError("every task must have a valid state")
        if isinstance(task.priority, bool) or not isinstance(task.priority, int):
            raise ValueError("every task must have an integer priority")
        if task.priority not in range(1, 6):
            raise ValueError("every task priority must be from 1 to 5")

    terminal_states = {TaskState.COMPLETED, TaskState.CANCELLED}
    return sorted(
        tasks,
        key=lambda task: (
            task.state in terminal_states,
            -task.priority,
        ),
    )
