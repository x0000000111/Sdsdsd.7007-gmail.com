import unittest

from saada.postgres import (
    AuditOutboxLeaseLost,
    AuditOutboxPublisher,
    PostgresAuditOutboxRepository,
)


class FakeCursor:
    def __init__(self, rows=None, rowcount=1):
        self.rows = list(rows or [])
        self.rowcount = rowcount
        self.statements = []

    def execute(self, sql, params=None):
        self.statements.append((sql, params))

    def fetchall(self):
        return self.rows

    def close(self):
        pass


class FakeConnection:
    def __init__(self, cursor):
        self.fake_cursor = cursor
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return self.fake_cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class FakePublisherRepository:
    def __init__(self, events):
        self.events = events
        self.acked = []
        self.failed = []

    def claim_batch(self, worker_id, *, limit=25, lease_seconds=60):
        return self.events

    def mark_delivered(self, event_id, worker_id):
        self.acked.append((event_id, worker_id))

    def mark_failed(self, event_id, worker_id, error):
        self.failed.append((event_id, worker_id, str(error)))


class PostgresAuditOutboxRepositoryTests(unittest.TestCase):
    def test_claim_batch_uses_skip_locked_and_commits(self):
        event = (
            "event-1", "tenant-1", "subject-1", "create_task", "task",
            "task-1", "succeeded", "request-1", {"safe": True}, "2026-12-05T00:00:00Z"
        )
        cursor = FakeCursor(rows=[event])
        connection = FakeConnection(cursor)
        repository = PostgresAuditOutboxRepository(lambda: connection)
        claimed = repository.claim_batch("worker-a", limit=1, lease_seconds=30)

        self.assertEqual(len(claimed), 1)
        self.assertEqual(claimed[0]["event_id"], "event-1")
        sql = "\n".join(statement for statement, _ in cursor.statements)
        self.assertIn("FOR UPDATE SKIP LOCKED", sql)
        self.assertIn("delivery_attempts = event.delivery_attempts + 1", sql)
        self.assertTrue(connection.committed)
        self.assertFalse(connection.rolled_back)
        self.assertTrue(connection.closed)

    def test_invalid_claim_limits_fail_before_opening_connection(self):
        opened = []
        repository = PostgresAuditOutboxRepository(lambda: opened.append(True))
        with self.assertRaises(ValueError):
            repository.claim_batch("worker-a", limit=0)
        self.assertEqual(opened, [])

    def test_ack_requires_current_lease_owner(self):
        cursor = FakeCursor(rowcount=0)
        connection = FakeConnection(cursor)
        repository = PostgresAuditOutboxRepository(lambda: connection)
        with self.assertRaises(AuditOutboxLeaseLost):
            repository.mark_delivered("event-1", "wrong-worker")
        self.assertTrue(connection.rolled_back)
        self.assertFalse(connection.committed)

    def test_mark_failed_uses_bounded_exponential_backoff(self):
        cursor = FakeCursor(rowcount=1)
        connection = FakeConnection(cursor)
        repository = PostgresAuditOutboxRepository(lambda: connection)
        repository.mark_failed(
            "event-1", "worker-a", "temporary delivery failure",
            base_backoff_seconds=5, max_backoff_seconds=300,
        )
        sql, params = cursor.statements[0]
        self.assertIn("power(2, GREATEST(delivery_attempts - 1, 0))", sql)
        self.assertIn("dead_lettered_at = CASE", sql)
        self.assertEqual(params[0], "temporary delivery failure")
        self.assertTrue(connection.committed)


class AuditOutboxPublisherTests(unittest.TestCase):
    def test_dispatches_success_and_records_failure(self):
        events = [
            {"event_id": "event-ok"},
            {"event_id": "event-fail"},
        ]
        repository = FakePublisherRepository(events)
        publisher = AuditOutboxPublisher(repository)

        def deliver(event):
            if event["event_id"] == "event-fail":
                raise OSError("destination unavailable")

        result = publisher.run_once("worker-a", deliver, limit=2)
        self.assertEqual(result, {"claimed": 2, "delivered": 1, "failed": 1})
        self.assertEqual(repository.acked, [("event-ok", "worker-a")])
        self.assertEqual(repository.failed[0][:2], ("event-fail", "worker-a"))

    def test_delivery_callback_is_required(self):
        publisher = AuditOutboxPublisher(FakePublisherRepository([]))
        with self.assertRaises(TypeError):
            publisher.run_once("worker-a", None)


if __name__ == "__main__":
    unittest.main()
