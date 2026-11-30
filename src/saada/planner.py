"""Deterministic, side-effect-free task planning for the SAADA coordinator."""

from dataclasses import dataclass

from .tasks import Task, TaskState, prioritize_tasks


@dataclass(frozen=True)
class TaskPlan:
    """A snapshot of ready, waiting, and dependency-blocked work."""

    ready: tuple[Task, ...]
    waiting: tuple[Task, ...]
    blocked: tuple[Task, ...]


def plan_tasks(
    tasks: list[Task],
    dependencies: dict[str, tuple[str, ...] | list[str]] | None = None,
) -> TaskPlan:
    """Plan work by dependency readiness, then priority, without executing it.

    A dependency is satisfied only when its task is completed. A cancelled
    prerequisite makes its dependent task blocked. Cycles and unknown task IDs
    are rejected instead of producing a misleading execution plan.
    """
    if not isinstance(tasks, list):
        raise TypeError("tasks must be a list")

    ordered = prioritize_tasks(tasks)
    by_id = {task.task_id: task for task in ordered}
    if len(by_id) != len(ordered):
        raise ValueError("task IDs must be unique")

    if dependencies is None:
        dependencies = {}
    if not isinstance(dependencies, dict):
        raise TypeError("dependencies must be a dictionary")

    graph: dict[str, tuple[str, ...]] = {}
    for task_id, required in dependencies.items():
        if task_id not in by_id:
            raise ValueError(f"unknown task ID in dependency map: {task_id}")
        if isinstance(required, (str, bytes)) or not isinstance(required, (list, tuple)):
            raise TypeError("each dependency list must be a list or tuple")
        if any(not isinstance(item, str) or not item.strip() for item in required):
            raise ValueError("dependency IDs must be non-empty strings")
        unique_required = tuple(dict.fromkeys(required))
        for dependency_id in unique_required:
            if dependency_id not in by_id:
                raise ValueError(f"unknown dependency task ID: {dependency_id}")
            if dependency_id == task_id:
                raise ValueError("a task cannot depend on itself")
        graph[task_id] = unique_required

    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(task_id: str) -> None:
        if task_id in visiting:
            raise ValueError("dependency graph contains a cycle")
        if task_id in visited:
            return
        visiting.add(task_id)
        for dependency_id in graph.get(task_id, ()):
            visit(dependency_id)
        visiting.remove(task_id)
        visited.add(task_id)

    for task_id in by_id:
        visit(task_id)

    ready: list[Task] = []
    waiting: list[Task] = []
    blocked: list[Task] = []

    for task in ordered:
        if task.state in {TaskState.COMPLETED, TaskState.CANCELLED}:
            continue
        required = graph.get(task.task_id, ())
        if any(by_id[item].state == TaskState.CANCELLED for item in required):
            blocked.append(task)
        elif all(by_id[item].state == TaskState.COMPLETED for item in required):
            ready.append(task)
        else:
            waiting.append(task)

    return TaskPlan(
        ready=tuple(prioritize_tasks(ready)),
        waiting=tuple(prioritize_tasks(waiting)),
        blocked=tuple(prioritize_tasks(blocked)),
    )
