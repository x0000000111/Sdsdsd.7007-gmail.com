"""SQLite-backed task repository for local SAADA deployments.

The repository stores task metadata only. It does not store credentials,
approval records, audit events, or execute tasks. Production deployments still
need managed database operations, encryption-at-rest policy, backups, and
access controls around the database file.
"""

import sqlite3
from pathlib import Path
from threading import RLock

from .tasks import Task, TaskState, create_task, transition_task


class TaskRepository:
    """Small transactional SQLite store for the task lifecycle."""

    def __init__(self, database_path: str | Path) -> None:
        if not isinstance(database_path, (str, Path)) or not str(database_path).strip():
            raise ValueError("database_path must be a non-empty path")
        self._database_path = str(database_path)
        self._lock = RLock()
        self._connection = sqlite3.connect(
            self._database_path, check_same_thread=False, isolation_level=None
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._connection.execute("PRAGMA busy_timeout = 5000")
        self._connection.execute("PRAGMA synchronous = FULL")
        if self._database_path != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                state TEXT NOT NULL CHECK (
                    state IN ('pending', 'in_progress', 'blocked', 'completed', 'cancelled')
                ),
                priority INTEGER NOT NULL CHECK (priority BETWEEN 1 AND 5)
            )
            """
        )

    def close(self) -> None:
        """Close the underlying database connection."""
        with self._lock:
            self._connection.close()

    def __enter__(self) -> "TaskRepository":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Task:
        return Task(
            task_id=row["task_id"],
            title=row["title"],
            description=row["description"],
            state=TaskState(row["state"]),
            priority=row["priority"],
        )

    def create(self, *, task_id: str, title: str, description: str = "", priority: int = 3) -> Task:
        task = create_task(
            task_id=task_id, title=title, description=description, priority=priority
        )
        with self._lock:
            try:
                self._connection.execute(
                    "INSERT INTO tasks(task_id, title, description, state, priority) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (task.task_id, task.title, task.description, task.state.value, task.priority),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError("task ID already exists") from exc
        return task

    def get(self, task_id: str) -> Task | None:
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be a non-empty string")
        with self._lock:
            row = self._connection.execute(
                "SELECT task_id, title, description, state, priority FROM tasks WHERE task_id = ?",
                (task_id.strip(),),
            ).fetchone()
        return self._from_row(row) if row else None

    def list(self) -> list[Task]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT task_id, title, description, state, priority FROM tasks "
                "ORDER BY task_id ASC"
            ).fetchall()
        return [self._from_row(row) for row in rows]

    def transition(self, task_id: str, target: TaskState) -> Task:
        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be a non-empty string")
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                row = self._connection.execute(
                    "SELECT task_id, title, description, state, priority "
                    "FROM tasks WHERE task_id = ?",
                    (task_id.strip(),),
                ).fetchone()
                if row is None:
                    raise KeyError("task not found")
                updated = transition_task(self._from_row(row), target)
                self._connection.execute(
                    "UPDATE tasks SET state = ? WHERE task_id = ?",
                    (updated.state.value, updated.task_id),
                )
                self._connection.execute("COMMIT")
                return updated
            except Exception:
                self._connection.execute("ROLLBACK")
                raise
