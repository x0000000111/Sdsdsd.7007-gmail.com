"""SQLite task repository with per-identity tenant scoping."""
import sqlite3
from datetime import datetime, timezone


class TaskRepository:
    def __init__(self, path=":memory:"):
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("""CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL,
            owner_id TEXT NOT NULL
        )""")
        # Existing unscoped records are quarantined from authenticated tenants.
        columns = {row["name"] for row in self._db.execute("PRAGMA table_info(tasks)")}
        if "owner_id" not in columns:
            self._db.execute(
                "ALTER TABLE tasks ADD COLUMN owner_id TEXT NOT NULL "
                "DEFAULT '__legacy_unassigned__'"
            )
        self._db.execute(
            "CREATE INDEX IF NOT EXISTS idx_tasks_owner_created "
            "ON tasks(owner_id, created_at, task_id)"
        )
        self._db.commit()

    def create(self, owner_id, task_id, title):
        if not isinstance(owner_id, str) or not owner_id.strip():
            raise ValueError("owner_id_required")
        now = datetime.now(timezone.utc).isoformat()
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
        rows = self._db.execute(
            """SELECT task_id,title,created_at FROM tasks
               WHERE owner_id=? ORDER BY created_at, task_id""",
            (owner_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def close(self):
        self._db.close()
