import unittest
from uuid import uuid4

from saada.postgres_repository import IdempotencyConflict, PostgresTaskRepository


class Cursor:
    def __init__(self, connection):
        self.connection = connection
        self.result = None
        self.description = [("id",), ("title",), ("description",), ("priority",),
                            ("state",), ("created_at",), ("updated_at",)]

    def execute(self, sql, params):
        self.connection.sql.append(sql)
        if "INSERT INTO idempotency_keys" in sql:
            self.result = ("reserved",) if self.connection.reserve else None
        elif "SELECT request_hash, response_body" in sql:
            self.result = (self.connection.old_hash, self.connection.old_body)
        elif "SELECT id::text AS id, state FROM tasks" in sql:
            self.result = ("task-id", self.connection.current_state)
        elif "UPDATE tasks SET state" in sql:
            self.connection.updated_state = params[0]
            self.result = ("task-id", "Example", None, "normal", params[0],
                           "created", "updated")
        elif "INSERT INTO audit_outbox" in sql and self.connection.fail_audit:
            raise RuntimeError("audit failed")
        else:
            self.result = None

    def fetchone(self):
        value, self.result = self.result, None
        return value

    def close(self):
        pass


class Connection:
    def __init__(self, current_state="queued", reserve=True,
                 old_hash=None, old_body=None, fail_audit=False):
        self.current_state = current_state
        self.reserve = reserve
        self.old_hash = old_hash
        self.old_body = old_body
        self.fail_audit = fail_audit
        self.sql = []
        self.updated_state = None
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, kind, value, traceback):
        self.committed = kind is None
        self.rolled_back = kind is not None
        return False

    def cursor(self):
        return Cursor(self)

    def close(self):
        self.closed = True


class TransitionRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.tenant = str(uuid4())
        self.task = str(uuid4())
        self.key = "transition-key-123456"

    def call(self, connection, state="running", reason="worker started"):
        repo = PostgresTaskRepository(lambda: connection)
        return repo.transition_task(
            self.tenant, "subject-1", self.task, state,
            "request-1", self.key, reason,
        )

    def test_transition_locks_task_updates_and_audits_atomically(self):
        connection = Connection()
        result = self.call(connection)
        self.assertEqual(result["state"], "running")
        self.assertEqual(connection.updated_state, "running")
        self.assertTrue(any("FOR UPDATE" in sql and "FROM tasks" in sql
                            for sql in connection.sql))
        self.assertTrue(any("INSERT INTO audit_outbox" in sql for sql in connection.sql))
        self.assertTrue(any("UPDATE idempotency_keys" in sql for sql in connection.sql))
        self.assertTrue(connection.committed)
        self.assertTrue(connection.closed)

    def test_terminal_state_cannot_transition_and_rolls_back_reservation(self):
        connection = Connection(current_state="succeeded")
        with self.assertRaises(ValueError):
            self.call(connection, "running")
        self.assertTrue(connection.rolled_back)
        self.assertIsNone(connection.updated_state)
        self.assertTrue(connection.closed)

    def test_audit_failure_rolls_back_task_transition(self):
        connection = Connection(fail_audit=True)
        with self.assertRaisesRegex(RuntimeError, "audit failed"):
            self.call(connection)
        self.assertEqual(connection.updated_state, "running")
        self.assertTrue(connection.rolled_back)
        self.assertTrue(connection.closed)

    def test_matching_idempotent_retry_replays_stored_response(self):
        import hashlib
        import json
        canonical = json.dumps(
            {"operation": "task.transition", "task_id": self.task,
             "next_state": "running", "reason": "worker started"},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")
        body = {"id": self.task, "state": "running"}
        connection = Connection(
            reserve=False, old_hash=hashlib.sha256(canonical).digest(),
            old_body=body,
        )
        self.assertEqual(self.call(connection), body)
        self.assertFalse(any("FROM tasks" in sql for sql in connection.sql))
        self.assertTrue(connection.committed)

    def test_same_key_different_transition_payload_is_rejected(self):
        connection = Connection(reserve=False, old_hash=b"not-the-request", old_body={})
        with self.assertRaises(IdempotencyConflict):
            self.call(connection)
        self.assertTrue(connection.rolled_back)


if __name__ == "__main__":
    unittest.main()
