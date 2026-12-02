import unittest
from uuid import uuid4

from saada.postgres import tenant_transaction


class FakeCursor:
    def __init__(self, connection):
        self.connection = connection
        self.closed = False

    def execute(self, statement, parameters):
        self.connection.executed.append((statement, parameters))

    def close(self):
        self.closed = True


class FakeConnection:
    def __init__(self):
        self.executed = []
        self.cursor_instance = None
        self.committed = False
        self.rolled_back = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if exc_type is None:
            self.committed = True
        else:
            self.rolled_back = True
        return False

    def cursor(self):
        self.cursor_instance = FakeCursor(self)
        return self.cursor_instance


class TenantTransactionTests(unittest.TestCase):
    def test_sets_normalized_tenant_and_preserves_opaque_subject(self):
        connection = FakeConnection()
        tenant_id = str(uuid4()).upper()
        subject = "  subject-7  "

        with tenant_transaction(connection, tenant_id, subject) as cursor:
            self.assertIs(cursor, connection.cursor_instance)
            statement, parameters = connection.executed[0]
            self.assertIn("set_config('app.tenant_id', %s, true)", statement)
            self.assertIn("set_config('app.subject_id', %s, true)", statement)
            self.assertEqual(parameters, (tenant_id.lower(), subject))
            self.assertFalse(connection.committed)

        self.assertTrue(connection.committed)
        self.assertFalse(connection.rolled_back)
        self.assertTrue(connection.cursor_instance.closed)

    def test_rolls_back_and_closes_cursor_when_work_fails(self):
        connection = FakeConnection()
        with self.assertRaisesRegex(RuntimeError, "operation failed"):
            with tenant_transaction(connection, str(uuid4()), "subject-1"):
                raise RuntimeError("operation failed")
        self.assertTrue(connection.rolled_back)
        self.assertFalse(connection.committed)
        self.assertTrue(connection.cursor_instance.closed)

    def test_rejects_invalid_tenant_before_opening_transaction(self):
        connection = FakeConnection()
        with self.assertRaisesRegex(ValueError, "invalid_tenant_id"):
            with tenant_transaction(connection, "not-a-uuid", "subject-1"):
                self.fail("transaction must not start")
        self.assertEqual(connection.executed, [])
        self.assertIsNone(connection.cursor_instance)

    def test_rejects_empty_or_oversized_subject(self):
        for subject in (" ", "x" * 257, None):
            connection = FakeConnection()
            with self.subTest(subject=subject):
                with self.assertRaisesRegex(ValueError, "invalid_subject_id"):
                    with tenant_transaction(connection, str(uuid4()), subject):
                        self.fail("transaction must not start")
                self.assertEqual(connection.executed, [])


if __name__ == "__main__":
    unittest.main()
