import unittest
from uuid import uuid4

from saada.postgres_repository import PostgresTaskRepository


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection
        self.description = [
            ("id",), ("title",), ("description",), ("priority",),
            ("state",), ("created_at",), ("updated_at",),
        ]
        self.closed = False
        self._row = (
            "task-uuid", "Example", None, "normal", "queued",
            "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z",
        )

    def execute(self, statement, parameters):
        self.connection.statements.append((statement, parameters))
        if self.connection.fail_on_audit and "INSERT INTO audit_outbox" in statement:
            raise RuntimeError("audit insert failed")

    def fetchone(self):
        return self._row

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self, fail_on_audit=False):
        self.statements = []
        self.fail_on_audit = fail_on_audit
        self.committed = False
        self.rolled_back = False
        self.cursor_instance = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.committed = exc_type is None
        self.rolled_back = exc_type is not None
        return False

    def cursor(self):
        self.cursor_instance = FakeCursor(self)
        return self.cursor_instance


class PostgresTaskRepositoryTests(unittest.TestCase):
    def test_task_and_audit_outbox_share_one_transaction(self):
        connection = FakeConnection()
        repository = PostgresTaskRepository(lambda: connection)
        tenant_id = str(uuid4())

        task = repository.create_task(
            tenant_id, "firebase|opaque-subject", "  Example  ", "request-123"
        )

        self.assertEqual(task["id"], "task-uuid")
        self.assertEqual(len(connection.statements), 2)
        self.assertIn("INSERT INTO tasks", connection.statements[0][0])
        self.assertIn("INSERT INTO audit_outbox", connection.statements[1][0])
        self.assertEqual(connection.statements[0][1][1], "firebase|opaque-subject")
        self.assertEqual(connection.statements[1][1][1], "firebase|opaque-subject")
        self.assertTrue(connection.committed)
        self.assertFalse(connection.rolled_back)
        self.assertTrue(connection.cursor_instance.closed)

    def test_audit_failure_rolls_back_task_creation(self):
        connection = FakeConnection(fail_on_audit=True)
        repository = PostgresTaskRepository(lambda: connection)

        with self.assertRaisesRegex(RuntimeError, "audit insert failed"):
            repository.create_task(
                str(uuid4()), "subject-1", "Example", "request-456"
            )

        self.assertTrue(connection.rolled_back)
        self.assertFalse(connection.committed)
        self.assertEqual(len(connection.statements), 2)
        self.assertTrue(connection.cursor_instance.closed)

    def test_invalid_input_does_not_open_connection(self):
        opened = []
        repository = PostgresTaskRepository(
            lambda: opened.append(True) or FakeConnection()
        )

        with self.assertRaisesRegex(ValueError, "invalid_title"):
            repository.create_task(str(uuid4()), "subject-1", " ", "request-1")
        self.assertEqual(opened, [])

    def test_invalid_factory_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "connection_factory_required"):
            PostgresTaskRepository(None)


if __name__ == "__main__":
    unittest.main()
