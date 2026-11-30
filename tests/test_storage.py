"""Tests for the SQLite task repository."""

import tempfile
import unittest
from pathlib import Path

from saada.storage import TaskRepository
from saada.tasks import TaskState


class TaskRepositoryTests(unittest.TestCase):
    def test_create_get_and_list_tasks(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "saada.sqlite3"
            with TaskRepository(path) as repository:
                self.assertEqual(repository._connection.execute("PRAGMA synchronous").fetchone()[0], 2)
                created = repository.create(
                    task_id="task-1", title="Persist task", description="local", priority=4
                )
                self.assertEqual(repository.get("task-1"), created)
                self.assertEqual(repository.list(), [created])

    def test_duplicate_ids_are_rejected(self):
        with TaskRepository(":memory:") as repository:
            repository.create(task_id="task-1", title="First")
            with self.assertRaises(ValueError):
                repository.create(task_id="task-1", title="Duplicate")

    def test_transitions_are_validated_and_persisted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "saada.sqlite3"
            with TaskRepository(path) as repository:
                repository.create(task_id="task-1", title="Transition")
                started = repository.transition("task-1", TaskState.IN_PROGRESS)
                self.assertEqual(started.state, TaskState.IN_PROGRESS)
                completed = repository.transition("task-1", TaskState.COMPLETED)
                self.assertEqual(completed.state, TaskState.COMPLETED)
                with self.assertRaises(ValueError):
                    repository.transition("task-1", TaskState.IN_PROGRESS)

            with TaskRepository(path) as reopened:
                self.assertEqual(
                    reopened.get("task-1").state, TaskState.COMPLETED
                )

    def test_missing_task_is_not_created_by_transition(self):
        with TaskRepository(":memory:") as repository:
            with self.assertRaises(KeyError):
                repository.transition("missing", TaskState.IN_PROGRESS)
            self.assertEqual(repository.list(), [])

    def test_invalid_database_path_is_rejected(self):
        with self.assertRaises(ValueError):
            TaskRepository(" ")


if __name__ == "__main__":
    unittest.main()
