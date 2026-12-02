"""SQLite task repository with per-identity tenant scoping."""
import os
import sqlite3
import tempfile
import threading
from pathlib import Path
from datetime import datetime, timezone


class TaskRepository:
    def __init__(self, path=":memory:"):
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self._migrate_schema()

    def _migrate_schema(self):
        with self._lock:
            self._db.execute("BEGIN IMMEDIATE")
            try:
                exists = self._db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='tasks'"
                ).fetchone()
                if not exists:
                    self._create_tasks_table()
                else:
                    info = self._db.execute("PRAGMA table_info(tasks)").fetchall()
                    columns = {row["name"] for row in info}
                    primary_key = {row["name"] for row in info if row["pk"]}
                    if "owner_id" not in columns or primary_key != {"owner_id", "task_id"}:
                        self._db.execute("ALTER TABLE tasks RENAME TO tasks_legacy_migration")
                        self._create_tasks_table()
                        legacy_columns = {
                            row["name"] for row in self._db.execute(
                                "PRAGMA table_info(tasks_legacy_migration)"
                            ).fetchall()
                        }
                        if {"task_id", "title", "created_at"}.issubset(legacy_columns):
                            owner_expr = (
                                "owner_id" if "owner_id" in legacy_columns
                                else "'__legacy_unassigned__'"
                            )
                            self._db.execute(
                                "INSERT OR IGNORE INTO tasks(task_id,title,created_at,owner_id) "
                                f"SELECT task_id,title,created_at,{owner_expr} "
                                "FROM tasks_legacy_migration"
                            )
                        self._db.execute("DROP TABLE tasks_legacy_migration")
                self._db.execute(
                    "CREATE INDEX IF NOT EXISTS idx_tasks_owner_created "
                    "ON tasks(owner_id, created_at, task_id)"
                )
                self._db.commit()
            except Exception:
                self._db.rollback()
                raise

    def _create_tasks_table(self):
        self._db.execute("""CREATE TABLE tasks (
            task_id TEXT NOT NULL, title TEXT NOT NULL, created_at TEXT NOT NULL,
            owner_id TEXT NOT NULL, PRIMARY KEY(owner_id, task_id)
        )""")

    def create(self, owner_id, task_id, title):
        if not isinstance(owner_id, str) or not owner_id.strip():
            raise ValueError("owner_id_required")
        if not isinstance(task_id, str) or not task_id.strip() or len(task_id.strip()) > 128:
            raise ValueError("invalid_task_id")
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
            raise ValueError("invalid_title")
        task_id = task_id.strip()
        title = title.strip()
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            try:
                self._db.execute(
                    "INSERT INTO tasks(task_id,title,created_at,owner_id) VALUES(?,?,?,?)",
                    (task_id, title, now, owner_id),
                )
                self._db.commit()
            except sqlite3.IntegrityError as exc:
                raise ValueError("task_id_already_exists") from exc
        return {"task_id": task_id, "title": title, "created_at": now}

    def list_for_owner(self, owner_id):
        if not isinstance(owner_id, str) or not owner_id.strip():
            raise ValueError("owner_id_required")
        with self._lock:
            rows = self._db.execute(
                """SELECT task_id,title,created_at FROM tasks
                   WHERE owner_id=? ORDER BY created_at, task_id""",
                (owner_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def backup_to(self, destination):
        """Create and verify an atomic SQLite backup at destination."""
        if not isinstance(destination, (str, os.PathLike)) or not str(destination).strip():
            raise ValueError("backup_destination_required")
        target = Path(destination).expanduser().resolve()
        if not target.parent.is_dir():
            raise ValueError("backup_directory_missing")

        temporary_path = None
        with self._lock:
            source = self._db.execute("PRAGMA database_list").fetchone()["file"]
            if source and Path(source).expanduser().resolve() == target:
                raise ValueError("backup_destination_is_source")
            try:
                descriptor, temporary_name = tempfile.mkstemp(
                    prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
                )
                os.close(descriptor)
                temporary_path = Path(temporary_name)
                backup_db = sqlite3.connect(str(temporary_path))
                try:
                    self._db.backup(backup_db)
                    integrity = backup_db.execute("PRAGMA integrity_check").fetchone()
                    if not integrity or integrity[0] != "ok":
                        raise sqlite3.DatabaseError("backup_integrity_check_failed")
                finally:
                    backup_db.close()
                os.replace(str(temporary_path), str(target))
                temporary_path = None
            finally:
                if temporary_path is not None:
                    try:
                        temporary_path.unlink()
                    except FileNotFoundError:
                        pass
        return str(target)

    def close(self):
        with self._lock:
            self._db.close()
