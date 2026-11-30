"""Local coordinator entry point for deterministic SAADA task planning.

This module does not generate tasks from natural language, execute work, call
models, persist data, or contact external services.
"""

from dataclasses import dataclass

from .planner import TaskPlan, plan_tasks
from .policy import evaluate_action
from .tasks import Task


@dataclass(frozen=True)
class CoordinationResult:
    """Validated objective paired with a deterministic task plan."""

    objective: str
    plan: TaskPlan


def coordinate(
    objective: str,
    tasks: list[Task],
    dependencies: dict[str, tuple[str, ...] | list[str]] | None = None,
) -> CoordinationResult:
    """Validate a user-supplied objective and produce a policy-gated plan."""
    if not isinstance(objective, str) or not objective.strip():
        raise ValueError("objective must be a non-empty string")
    normalized = objective.strip()
    if len(normalized) > 1000:
        raise ValueError("objective exceeds 1000 characters")

    decision = evaluate_action("task.plan")
    if not decision.allowed:
        raise PermissionError("task planning is not permitted")

    return CoordinationResult(
        objective=normalized,
        plan=plan_tasks(tasks, dependencies),
    )
