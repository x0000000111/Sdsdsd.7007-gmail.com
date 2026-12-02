import unittest
from datetime import datetime, timezone
from uuid import uuid4

from saada.postgres_repository import PostgresTaskRepository


class Cursor:
    def __init__(self, rows):
        self.rows = rows
        self.description = [(name,) for name in (
            "id", "title", "description", "priority", "state", "created_at", "updated_at"
        )]
        self.statement = None
        self.parameters = None
        self.closed = False

    def execute(self, statement, parameters):
        self.statement, self.parameters = statement, parameters

    def fetchall(self):
        return self.rows

    def close(self):
        self.closed = True


class Connection:
    def __init__(self, rows):
        self.db_cursor = Cursor(rows)
        self.closed = False
        self.committed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, *_):
        self.committed = exc_type is None
        return False

    def cursor(self):
        return self.db_cursor

    def close(self):
        self.closed = True


class TaskPaginationTests(unittest.TestCase):
    def row(self, task_id=None):
        return (
            str(task_id or uuid4()), "Task", None, "normal", "queued",
            datetime(2026, 12, 1, tzinfo=timezone.utc),
            datetime(2026, 12, 2, tzinfo=timezone.utc),
        )

    def test_list_is_tenant_and_owner_scoped_and_returns_cursor(self):
        connection = Connection([self.row(), self.row()])
        repo = PostgresTaskRepository(lambda: connection)
        result = repo.list_tasks(str(uuid4()), "verified-subject", limit=1)
        sql, params = connection.db_cursor.statement, connection.db_cursor.parameters
        self.assertIn("tenant_id = %s::uuid", sql)
        self.assertIn("owner_subject = %s", sql)
        self.assertIn("ORDER BY updated_at DESC, id DESC LIMIT %s", sql)
        self.assertEqual(params[-1], 2)
        self.assertEqual(len(result["items"]), 1)
        self.assertIsInstance(result["next_cursor"], str)
        self.assertTrue(connection.committed)
        self.assertTrue(connection.closed)
        self.assertTrue(connection.db_cursor.closed)

    def test_cursor_adds_keyset_boundary(self):
        connection = Connection([self.row()])
        repo = PostgresTaskRepository(lambda: connection)
        cursor = repo._encode_cursor(
            datetime(2026, 12, 2, tzinfo=timezone.utc), str(uuid4())
        )
        repo.list_tasks(str(uuid4()), "verified-subject", cursor=cursor)
        self.assertIn("(updated_at, id) < (%s::timestamptz, %s::uuid)",
                      connection.db_cursor.statement)

    def test_invalid_limit_does_not_open_connection(self):
        opened = []
        repo = PostgresTaskRepository(lambda: opened.append(True) or Connection([]))
        with self.assertRaisesRegex(ValueError, "invalid_limit"):
            repo.list_tasks(str(uuid4()), "subject", limit=101)
        self.assertEqual(opened, [])

    def test_invalid_cursor_is_rejected_before_connection(self):
        opened = []
        repo = PostgresTaskRepository(lambda: opened.append(True) or Connection([]))
        with self.assertRaisesRegex(ValueError, "invalid_cursor"):
            repo.list_tasks(str(uuid4()), "subject", cursor="not-a-cursor")
        self.assertEqual(opened, [])


if __name__ == "__main__":
    unittest.main()
