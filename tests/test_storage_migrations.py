import json
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from saada.storage import LEGACY_OWNER_ID, TaskRepository


class TaskRepositoryMigrationTests(unittest.TestCase):
    def test_backup_is_integrity_checked_and_restores_task_data(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "source.sqlite3"
            backup = Path(directory) / "backup.sqlite3"
            repository = TaskRepository(str(database))
            try:
                repository.create("user-a", "task-1", "important task")
                returned_path = repository.backup_to(backup)
                self.assertEqual(returned_path, str(backup.resolve()))
                restored = sqlite3.connect(backup)
                try:
                    self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                    row = restored.execute("SELECT owner_id,task_id,title FROM tasks").fetchone()
                    self.assertEqual(row, ("user-a", "task-1", "important task"))
                finally:
                    restored.close()
                restored_repository = TaskRepository(str(backup))
                try:
                    self.assertEqual(restored_repository.list_for_owner("user-a")[0]["title"], "important task")
                    self.assertEqual(restored_repository.list_for_owner("user-b"), [])
                finally:
                    restored_repository.close()
                with self.assertRaisesRegex(ValueError, "backup_destination_is_source"):
                    repository.backup_to(database)
            finally:
                repository.close()

    def test_backup_atomically_replaces_existing_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "source.sqlite3"
            backup = Path(directory) / "backup.sqlite3"
            backup.write_bytes(b"old incomplete backup")
            repository = TaskRepository(str(database))
            try:
                repository.create("user-a", "task-1", "verified content")
                repository.backup_to(backup)
                restored = sqlite3.connect(backup)
                try:
                    self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                    self.assertEqual(restored.execute("SELECT title FROM tasks").fetchone()[0], "verified content")
                finally:
                    restored.close()
                self.assertEqual(list(Path(directory).glob(".backup.sqlite3.*.tmp")), [])
            finally:
                repository.close()

    def test_backup_rejects_missing_directory_without_creating_temp_files(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "source.sqlite3"
            missing = Path(directory) / "missing"
            repository = TaskRepository(str(database))
            try:
                with self.assertRaisesRegex(ValueError, "backup_directory_missing"):
                    repository.backup_to(missing / "backup.sqlite3")
                self.assertEqual(list(Path(directory).iterdir()), [database])
            finally:
                repository.close()

    def test_backup_captures_all_completed_concurrent_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "source.sqlite3"
            backup = Path(directory) / "backup.sqlite3"
            repository = TaskRepository(str(database))
            try:
                with ThreadPoolExecutor(max_workers=8) as pool:
                    list(pool.map(lambda index: repository.create("user-a", f"task-{index}", f"title-{index}"), range(40)))
                repository.backup_to(backup)
                restored = sqlite3.connect(backup)
                try:
                    self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                    self.assertEqual(restored.execute("SELECT COUNT(*) FROM tasks WHERE owner_id='user-a'").fetchone()[0], 40)
                finally:
                    restored.close()
            finally:
                repository.close()

    def test_create_validates_task_fields_even_without_the_api(self):
        repository = TaskRepository()
        try:
            for task_id in [None, "", "   ", "x" * 129]:
                with self.subTest(task_id=task_id):
                    with self.assertRaisesRegex(ValueError, "invalid_task_id"):
                        repository.create("user-a", task_id, "valid title")
            for title in [None, "", "   ", "x" * 201]:
                with self.subTest(title=title):
                    with self.assertRaisesRegex(ValueError, "invalid_title"):
                        repository.create("user-a", "valid-id", title)
            created = repository.create("user-a", "  valid-id  ", "  valid title  ")
            self.assertEqual(created["task_id"], "valid-id")
            self.assertEqual(created["title"], "valid title")
        finally:
            repository.close()

    def test_legacy_rows_are_quarantined_and_tenant_ids_are_independent(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "legacy.sqlite3"
            connection = sqlite3.connect(database)
            connection.execute("""CREATE TABLE tasks (
                task_id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL
            )""")
            connection.execute("INSERT INTO tasks(task_id,title,created_at) VALUES(?,?,?)",
                               ("shared-id", "legacy task", "2024-01-01T00:00:00+00:00"))
            connection.commit()
            connection.close()
            repository = TaskRepository(str(database))
            try:
                self.assertEqual(repository.list_for_owner("user-a"), [])
                self.assertEqual(repository.list_for_owner("user-b"), [])
                repository.create("user-a", "shared-id", "user A task")
                repository.create("user-b", "shared-id", "user B task")
                self.assertEqual(repository.list_for_owner("user-a")[0]["title"], "user A task")
                self.assertEqual(repository.list_for_owner("user-b")[0]["title"], "user B task")
                with repository._lock:
                    legacy = repository._db.execute("SELECT task_id,title FROM tasks WHERE owner_id=?",
                                                     (LEGACY_OWNER_ID,)).fetchall()
                    info = repository._db.execute("PRAGMA table_info(tasks)").fetchall()
                self.assertEqual([(row["task_id"], row["title"]) for row in legacy],
                                 [("shared-id", "legacy task")])
                self.assertEqual({row["name"] for row in info if row["pk"]}, {"owner_id", "task_id"})
            finally:
                repository.close()

    def test_pr1_legacy_schema_is_fully_quarantined_before_old_table_is_dropped(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "pr1.sqlite3"
            connection = sqlite3.connect(database)
            connection.execute("""CREATE TABLE tasks (
                task_id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL,
                state TEXT NOT NULL, priority INTEGER NOT NULL
            )""")
            original = ("task-old", "Old title", "Keep this description", "in_progress", 4)
            connection.execute("INSERT INTO tasks VALUES(?,?,?,?,?)", original)
            connection.commit()
            connection.close()

            repository = TaskRepository(str(database))
            try:
                self.assertEqual(repository.list_for_owner("user-a"), [])
                self.assertEqual(repository.list_for_owner(LEGACY_OWNER_ID)[0]["title"], "Old title")
                with repository._lock:
                    quarantined = repository._db.execute(
                        "SELECT record_json FROM legacy_tasks_quarantine WHERE source_table='tasks'"
                    ).fetchall()
                    legacy_table = repository._db.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='tasks_legacy_migration'"
                    ).fetchone()
                self.assertEqual(len(quarantined), 1)
                self.assertEqual(json.loads(quarantined[0]["record_json"]), {
                    "task_id": "task-old", "title": "Old title",
                    "description": "Keep this description", "state": "in_progress",
                    "priority": 4,
                })
                self.assertIsNone(legacy_table)
            finally:
                repository.close()

    def test_unmappable_legacy_rows_are_still_preserved_in_quarantine(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / "unknown.sqlite3"
            connection = sqlite3.connect(database)
            connection.execute("CREATE TABLE tasks (legacy_key TEXT, payload TEXT)")
            connection.execute("INSERT INTO tasks VALUES(?,?)", ("k-1", "opaque-data"))
            connection.commit()
            connection.close()
            repository = TaskRepository(str(database))
            try:
                with repository._lock:
                    row = repository._db.execute(
                        "SELECT record_json FROM legacy_tasks_quarantine"
                    ).fetchone()
                self.assertEqual(json.loads(row["record_json"]),
                                 {"legacy_key": "k-1", "payload": "opaque-data"})
            finally:
                repository.close()


if __name__ == "__main__":
    unittest.main()
