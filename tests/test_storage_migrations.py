import sqlite3
import tempfile
import unittest
from pathlib import Path

from saada.storage import TaskRepository


class TaskRepositoryMigrationTests(unittest.TestCase):
    def test_legacy_rows_are_quarantined_and_tenant_ids_are_independent(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "legacy.sqlite3"
            connection = sqlite3.connect(database)
            connection.execute("""
                CREATE TABLE tasks (
                    task_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)
            connection.execute(
                "INSERT INTO tasks(task_id,title,created_at) VALUES(?,?,?)",
                ("shared-id", "legacy task", "2024-01-01T00:00:00+00:00"),
            )
            connection.commit()
            connection.close()

            repository = TaskRepository(str(database))
            try:
                self.assertEqual(repository.list_for_owner("user-a"), [])
                self.assertEqual(repository.list_for_owner("user-b"), [])

                repository.create("user-a", "shared-id", "user A task")
                repository.create("user-b", "shared-id", "user B task")
                self.assertEqual(
                    repository.list_for_owner("user-a")[0]["title"], "user A task"
                )
                self.assertEqual(
                    repository.list_for_owner("user-b")[0]["title"], "user B task"
                )

                with repository._lock:
                    legacy = repository._db.execute(
                        "SELECT task_id,title FROM tasks WHERE owner_id=?",
                        ("__legacy_unassigned__",),
                    ).fetchall()
                    info = repository._db.execute("PRAGMA table_info(tasks)").fetchall()
                self.assertEqual([(row["task_id"], row["title"]) for row in legacy],
                                 [("shared-id", "legacy task")])
                primary_key = {row["name"] for row in info if row["pk"]}
                self.assertEqual(primary_key, {"owner_id", "task_id"})
            finally:
                repository.close()


if __name__ == "__main__":
    unittest.main()
