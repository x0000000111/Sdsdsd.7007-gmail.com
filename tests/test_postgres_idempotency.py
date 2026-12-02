import hashlib
import json
import unittest
from uuid import uuid4

from saada.postgres_repository import IdempotencyConflict, PostgresTaskRepository


class FakeCursor:
    description = [("id",), ("title",), ("description",), ("priority",),
                   ("state",), ("created_at",), ("updated_at",)]

    def __init__(self, connection):
        self.connection = connection
        self.result = None

    def execute(self, statement, parameters):
        self.connection.statements.append((statement, parameters))
        if "INSERT INTO idempotency_keys" in statement:
            self.result = ("key-1234567890123456",) if self.connection.reserve else None
        elif "SELECT request_hash, response_body" in statement:
            self.result = (self.connection.existing_hash, self.connection.existing_body)
        elif "INSERT INTO tasks" in statement:
            self.result = ("task-1", "Example", None, "normal", "queued",
                           "2026-01-01T00:00:00Z", "2026-01-01T00:00:00Z")
        elif "INSERT INTO audit_outbox" in statement and self.connection.fail_audit:
            raise RuntimeError("audit insert failed")
        else:
            self.result = None

    def fetchone(self):
        result, self.result = self.result, None
        return result

    def close(self):
        pass


class FakeConnection:
    def __init__(self, reserve=True, existing_hash=None, existing_body=None,
                 fail_audit=False):
        self.reserve = reserve
        self.existing_hash = existing_hash
        self.existing_body = existing_body
        self.fail_audit = fail_audit
        self.statements = []
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.committed = exc_type is None
        self.rolled_back = exc_type is not None
        return False

    def cursor(self):
        return FakeCursor(self)


class IdempotencyTests(unittest.TestCase):
    key = "key-1234567890123456"

    def _hash(self, title="Example", description=None, priority="normal"):
        body = json.dumps(
            {"title": title, "description": description, "priority": priority},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")
        return hashlib.sha256(body).digest()

    def test_first_request_persists_response_with_task_and_audit(self):
        connection = FakeConnection()
        repository = PostgresTaskRepository(lambda: connection)
        result = repository.create_task(
            str(uuid4()), "subject-1", " Example ", "req-1",
            idempotency_key=self.key,
        )
        sql = [statement for statement, _ in connection.statements]
        self.assertEqual(result["id"], "task-1")
        self.assertTrue(any("INSERT INTO idempotency_keys" in s for s in sql))
        self.assertTrue(any("INSERT INTO tasks" in s for s in sql))
        self.assertTrue(any("INSERT INTO audit_outbox" in s for s in sql))
        self.assertTrue(any("UPDATE idempotency_keys" in s for s in sql))
        self.assertTrue(connection.committed)
        self.assertTrue(connection.closed)

    def test_matching_retry_returns_stored_response_without_new_task(self):
        stored = {"id": "task-original", "state": "queued"}
        connection = FakeConnection(
            reserve=False, existing_hash=self._hash(), existing_body=stored
        )
        repository = PostgresTaskRepository(lambda: connection)
        result = repository.create_task(
            str(uuid4()), "subject-1", "Example", "req-retry",
            idempotency_key=self.key,
        )
        self.assertEqual(result, stored)
        self.assertFalse(any("INSERT INTO tasks" in s for s, _ in connection.statements))
        self.assertTrue(connection.committed)

    def test_reusing_key_for_different_payload_is_rejected(self):
        connection = FakeConnection(
            reserve=False, existing_hash=self._hash("Different"),
            existing_body={"id": "old"},
        )
        repository = PostgresTaskRepository(lambda: connection)
        with self.assertRaises(IdempotencyConflict):
            repository.create_task(
                str(uuid4()), "subject-1", "Example", "req-2",
                idempotency_key=self.key,
            )
        self.assertTrue(connection.rolled_back)

    def test_audit_failure_rolls_back_task_and_idempotency_record(self):
        connection = FakeConnection(fail_audit=True)
        repository = PostgresTaskRepository(lambda: connection)
        with self.assertRaisesRegex(RuntimeError, "audit insert failed"):
            repository.create_task(
                str(uuid4()), "subject-1", "Example", "req-3",
                idempotency_key=self.key,
            )
        self.assertTrue(connection.rolled_back)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.closed)

    def test_rejects_short_idempotency_key_before_opening_connection(self):
        opened = []
        repository = PostgresTaskRepository(
            lambda: opened.append(True) or FakeConnection()
        )
        with self.assertRaisesRegex(ValueError, "invalid_idempotency_key"):
            repository.create_task(
                str(uuid4()), "subject-1", "Example", "req-4",
                idempotency_key="too-short",
            )
        self.assertEqual(opened, [])


if __name__ == "__main__":
    unittest.main()
