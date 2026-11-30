"""Tests for SAADA's in-memory task lifecycle."""

import unittest

from saada.tasks import (
    TaskState, create_task, prioritize_tasks, task_payload, transition_task,
)


class TaskLifecycleTests(unittest.TestCase):
    def test_new_task_starts_pending_and_serializes_cleanly(self):
        task = create_task(
            task_id="task-001", title="Define first workflow", priority=2
        )
        payload = task_payload(task)
        self.assertEqual(payload["state"], "pending")
        self.assertEqual(payload["priority"], 2)
        self.assertEqual(payload["task_id"], "task-001")

    def test_valid_lifecycle_transitions(self):
        task = create_task(task_id="task-002", title="Build coordinator")
        task = transition_task(task, TaskState.IN_PROGRESS)
        self.assertEqual(task.state, TaskState.IN_PROGRESS)
        task = transition_task(task, TaskState.BLOCKED)
        self.assertEqual(task.state, TaskState.BLOCKED)
        task = transition_task(task, TaskState.IN_PROGRESS)
        task = transition_task(task, TaskState.COMPLETED)
        self.assertEqual(task.state, TaskState.COMPLETED)

    def test_terminal_state_cannot_be_reopened(self):
        task = create_task(task_id="task-003", title="Close task")
        task = transition_task(task, TaskState.CANCELLED)
        with self.assertRaises(ValueError):
            transition_task(task, TaskState.IN_PROGRESS)

    def test_priority_orders_actionable_tasks_first_and_preserves_ties(self):
        low = create_task(task_id="low", title="Low", priority=1)
        high_a = create_task(task_id="high-a", title="High A", priority=5)
        high_b = create_task(task_id="high-b", title="High B", priority=5)
        done = transition_task(
            create_task(task_id="done", title="Done", priority=5),
            TaskState.IN_PROGRESS,
        )
        done = transition_task(done, TaskState.COMPLETED)
        source = [low, high_a, done, high_b]

        ordered = prioritize_tasks(source)

        self.assertEqual(
            [task.task_id for task in ordered],
            ["high-a", "high-b", "low", "done"],
        )
        self.assertEqual(source, [low, high_a, done, high_b])

    def test_prioritization_rejects_invalid_input(self):
        with self.assertRaises(TypeError):
            prioritize_tasks("not a task list")
        with self.assertRaises(TypeError):
            prioritize_tasks([object()])

    def test_invalid_fields_and_priority_are_rejected(self):
        for kwargs in (
            {"task_id": "", "title": "x"},
            {"task_id": "id", "title": " "},
            {"task_id": "id", "title": "x", "priority": True},
            {"task_id": "id", "title": "x", "priority": 6},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    create_task(**kwargs)


if __name__ == "__main__":
    unittest.main()
