import json
import unittest
from datetime import datetime, timezone

from saada.postgres import IdempotencyConflict, PostgresTaskRepository


class FakeCursor:
    def __init__(self, *, fail_on_audit=False):
        self.fail_on_audit = fail_on_audit
        self.last_row = None
        self.statements = []

    def execute(self, sql, params=None):
        self.statements.append((sql, params))
        if "INSERT INTO public.idempotency_keys" in sql:
            self.last_row = ("key-123456789012",)
        elif "INSERT INTO public.tasks" in sql:
            self.last_row = ("00000000-0000-4000-8000-000000000001",
                             "Atomic task", datetime(2026, 12, 5, tzinfo=timezone.utc))
        elif "INSERT INTO public.audit_outbox" in sql and self.fail_on_audit:
            raise OSError("simulated outbox failure")
        else:
            self.last_row = None

    def fetchone(self):
        row, self.last_row = self.last_row, None
        return row

    def close(self):
        pass


class FakeConnection:
    def __init__(self, *, fail_on_audit=False):
        self.fake_cursor = FakeCursor(fail_on_audit=fail_on_audit)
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


class PostgresAtomicWriteTests(unittest.TestCase):
    def test_task_and_outbox_share_one_transaction(self):
        connection = FakeConnection()
        repository = PostgresTaskRepository(lambda: connection)
        result = repository.create_task_with_audit(
            tenant_id="10000000-0000-4000-8000-000000000001",
            owner_subject="verified-subject",
            title="Atomic task",
            idempotency_key="key-123456789012",
            request_id="request-1",
        )
        sql = [statement for statement, _ in connection.fake_cursor.statements]
        self.assertEqual(result["status"], 201)
        self.assertTrue(connection.committed)
        self.assertFalse(connection.rolled_back)
        self.assertTrue(any("INSERT INTO public.tasks" in item for item in sql))
        self.assertTrue(any("INSERT INTO public.audit_outbox" in item for item in sql))
        self.assertTrue(any("UPDATE public.idempotency_keys" in item for item in sql))
        audit_params = next(
            params for statement, params in connection.fake_cursor.statements
            if "INSERT INTO public.audit_outbox" in statement
        )
        self.assertEqual(json.loads(audit_params[-1]), {"idempotency_used": True})
        self.assertNotIn("key-123456789012", audit_params[-1])
        self.assertEqual(sql[0], "BEGIN")

    def test_api_audit_event_uses_tenant_scoped_outbox_transaction(self):
        connection = FakeConnection()
        repository = PostgresTaskRepository(lambda: connection)
        repository.append_audit_event(
            tenant_id="10000000-0000-4000-8000-000000000001",
            actor_subject="verified-subject",
            action="list_tasks",
            outcome="succeeded",
            request_id="request-audit-1",
        )
        statements = connection.fake_cursor.statements
        self.assertEqual(statements[0][0], "BEGIN")
        self.assertIn("set_config('app.tenant_id'", statements[1][0])
        audit_sql, audit_params = next(
            item for item in statements if "INSERT INTO public.audit_outbox" in item[0]
        )
        self.assertIn("INSERT INTO public.audit_outbox", audit_sql)
        self.assertEqual(audit_params[0], "10000000-0000-4000-8000-000000000001")
        self.assertEqual(audit_params[1], "verified-subject")
        self.assertEqual(audit_params[2], "list_tasks")
        self.assertEqual(audit_params[5], "succeeded")
        self.assertTrue(connection.committed)
        self.assertFalse(connection.rolled_back)

    def test_outbox_failure_rolls_back_task_and_idempotency(self):
        connection = FakeConnection(fail_on_audit=True)
        repository = PostgresTaskRepository(lambda: connection)
        with self.assertRaises(OSError):
            repository.create_task_with_audit(
                tenant_id="10000000-0000-4000-8000-000000000001",
                owner_subject="verified-subject",
                title="Atomic task",
                idempotency_key="key-123456789012",
                request_id="request-2",
            )
        self.assertFalse(connection.committed)
        self.assertTrue(connection.rolled_back)
        self.assertTrue(connection.closed)


if __name__ == "__main__":
    unittest.main()
