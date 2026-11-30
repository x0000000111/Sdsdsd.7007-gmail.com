"""Tests for dependency-aware SAADA task planning."""

import unittest

from saada.planner import plan_tasks
from saada.tasks import TaskState, create_task, transition_task


class TaskPlannerTests(unittest.TestCase):
    def test_ready_tasks_are_priority_ordered_and_dependents_wait(self):
        prerequisite = create_task(
            task_id="setup", title="Prepare environment", priority=2
        )
        dependent = create_task(
            task_id="build", title="Build feature", priority=5
        )
        independent = create_task(
            task_id="docs", title="Write docs", priority=4
        )

        plan = plan_tasks(
            [prerequisite, dependent, independent],
            {"build": ["setup"]},
        )

        self.assertEqual(
            [task.task_id for task in plan.ready], ["docs", "setup"]
        )
        self.assertEqual(
            [task.task_id for task in plan.waiting], ["build"]
        )
        self.assertEqual(plan.blocked, ())

    def test_completed_prerequisite_releases_dependent(self):
        prerequisite = create_task(task_id="a", title="A")
        prerequisite = transition_task(prerequisite, TaskState.IN_PROGRESS)
        prerequisite = transition_task(prerequisite, TaskState.COMPLETED)
        dependent = create_task(task_id="b", title="B", priority=5)

        plan = plan_tasks([prerequisite, dependent], {"b": ["a"]})

        self.assertEqual([task.task_id for task in plan.ready], ["b"])
        self.assertEqual(plan.waiting, ())

    def test_cancelled_prerequisite_blocks_dependent(self):
        prerequisite = create_task(task_id="a", title="A")
        prerequisite = transition_task(prerequisite, TaskState.CANCELLED)
        dependent = create_task(task_id="b", title="B")

        plan = plan_tasks([prerequisite, dependent], {"b": ["a"]})

        self.assertEqual(plan.blocked, (dependent,))
        self.assertEqual(plan.ready, ())

    def test_unknown_ids_duplicates_and_cycles_are_rejected(self):
        a = create_task(task_id="a", title="A")
        b = create_task(task_id="b", title="B")
        with self.assertRaises(ValueError):
            plan_tasks([a, b], {"a": ["missing"]})
        with self.assertRaises(ValueError):
            plan_tasks([a, b], {"a": ["b"], "b": ["a"]})
        with self.assertRaises(ValueError):
            plan_tasks([a, a])

    def test_invalid_dependency_shape_is_rejected(self):
        a = create_task(task_id="a", title="A")
        with self.assertRaises(TypeError):
            plan_tasks([a], {"a": "not-a-list"})


if __name__ == "__main__":
    unittest.main()
