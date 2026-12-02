"""Small SQLite task repository used by the local API."""
import json
import sqlite3
from datetime import datetime, timezone

class TaskRepository:
    def __init__(self, path=":memory:"):
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("""CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL
        )""")
        self._db.commit()

    def create(self, task_id, title):
        now = datetime.now(timezone.utc).isoformat()
        try:
            self._db.execute("INSERT INTO tasks(task_id,title,created_at) VALUES(?,?,?)",
                             (task_id, title, now))
            self._db.commit()
        except sqlite3.IntegrityError as exc:
            raise ValueError("task_id_already_exists") from exc
        return {"task_id": task_id, "title": title, "created_at": now}

    def list(self):
        rows = self._db.execute(
            "SELECT task_id,title,created_at FROM tasks ORDER BY created_at, task_id"
        ).fetchall()
        return [dict(row) for row in rows]

    def close(self):
        self._db.close()
