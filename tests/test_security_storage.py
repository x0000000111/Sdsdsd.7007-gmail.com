"""Tests for durable local approval and audit persistence."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from saada.security_storage import SecurityRepository


NOW = "2026-11-30T12:00:00+00:00"
EXPIRY = "2026-12-01T12:00:00+00:00"


class SecurityRepositoryTests(unittest.TestCase):
    def test_approval_survives_reopen_and_is_bound_and_one_time(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "security.sqlite3"
            with SecurityRepository(path) as repo:
                self.assertEqual(repo._connection.execute("PRAGMA synchronous").fetchone()[0], 2)
                pending = repo.create_approval(
                    request_id="approval-1", requester_id="user-a", action="cloud.deploy",
                    resource_id="service-a", expires_at=EXPIRY, now=NOW,
                )
                self.assertEqual(pending.status, "pending")
                approved = repo.decide(
                    "approval-1", approver_id="user-b", decision="approved",
                    decided_at=NOW, now=NOW, audit_event_id="decision-1", audit_timestamp=NOW,
                )
                self.assertEqual(approved.status, "approved")
            with SecurityRepository(path) as reopened:
                self.assertEqual(reopened.get_approval("approval-1").status, "approved")
                consumed = reopened.consume(
                    "approval-1", action="cloud.deploy", resource_id="service-a",
                    consumed_at=NOW, now=NOW, actor_id="worker-1", audit_event_id="consume-1", audit_timestamp=NOW,
                )
                self.assertEqual(consumed.status, "consumed")
                with self.assertRaises(ValueError):
                    reopened.consume(
                        "approval-1", action="cloud.deploy", resource_id="service-a",
                        consumed_at=NOW, now=NOW, actor_id="worker-1",
                        audit_event_id="consume-duplicate", audit_timestamp=NOW,
                    )

    def test_wrong_resource_and_self_approval_are_rejected(self):
        with SecurityRepository(":memory:") as repo:
            repo.create_approval(
                request_id="approval-2", requester_id="same", action="cloud.deploy",
                resource_id="service-a", expires_at=EXPIRY, now=NOW,
            )
            with self.assertRaises(sqlite3.IntegrityError):
                repo._connection.execute(
                    "UPDATE approval_requests SET resource_id = 'other' WHERE request_id = 'approval-2'"
                )
            with self.assertRaises(sqlite3.IntegrityError):
                repo._connection.execute(
                    "DELETE FROM approval_requests WHERE request_id = 'approval-2'"
                )
            with self.assertRaises(sqlite3.IntegrityError):
                repo._connection.execute(
                    """INSERT OR REPLACE INTO approval_requests
                    (request_id, requester_id, action, resource_id, expires_at, status)
                    VALUES ('approval-2', 'replacement-user', 'cloud.delete',
                            'other-resource', ?, 'pending')""",
                    (EXPIRY,),
                )
            with self.assertRaises(ValueError):
                repo.decide("approval-2", approver_id="same", decision="approved",
                            decided_at=NOW, now=NOW, audit_event_id="decision-2", audit_timestamp=NOW)
            repo.decide("approval-2", approver_id="other", decision="approved",
                        decided_at=NOW, now=NOW, audit_event_id="decision-3",
                        audit_timestamp=NOW)
            with self.assertRaises(ValueError):
                repo.consume("approval-2", action="cloud.delete", resource_id="service-a",
                             consumed_at=NOW, now=NOW, actor_id="worker-2", audit_event_id="consume-wrong", audit_timestamp=NOW)

    def test_duplicate_approval_and_missing_request(self):
        with SecurityRepository(":memory:") as repo:
            args = dict(request_id="a", requester_id="u", action="x", resource_id="r",
                        expires_at=EXPIRY, now=NOW)
            repo.create_approval(**args)
            with self.assertRaises(ValueError):
                repo.create_approval(**args)
            with self.assertRaises(KeyError):
                repo.decide("missing", approver_id="b", decision="approved",
                            decided_at=NOW, now=NOW, audit_event_id="missing",
                            audit_timestamp=NOW)

    def test_audit_is_durable_bounded_and_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.sqlite3"
            with SecurityRepository(path) as repo:
                event = repo.append_audit(
                    event_id="event-1", timestamp=NOW, actor_id="opaque-1",
                    action="task.create", outcome="success", reason_code="created",
                )
                self.assertEqual(event.event_id, "event-1")
                with self.assertRaises(sqlite3.IntegrityError):
                    repo._connection.execute(
                        "UPDATE audit_events SET outcome = 'failure' WHERE event_id = 'event-1'"
                    )
                with self.assertRaises(sqlite3.IntegrityError):
                    repo._connection.execute(
                        "DELETE FROM audit_events WHERE event_id = 'event-1'"
                    )
                with self.assertRaises(sqlite3.IntegrityError):
                    repo._connection.execute(
                        """INSERT OR REPLACE INTO audit_events
                        (event_id, timestamp, actor_id, action, outcome, reason_code)
                        VALUES ('event-1', ?, ?, ?, ?, ?)""",
                        (NOW, "opaque-2", "task.delete", "success", "replaced"),
                    )
                with self.assertRaises(ValueError):
                    repo.append_audit(
                        event_id="event-1", timestamp=NOW, actor_id="opaque-1",
                        action="task.create", outcome="success", reason_code="created",
                    )
            with SecurityRepository(path) as reopened:
                self.assertEqual(reopened.list_audit()[0].event_id, "event-1")

    def test_approval_transition_and_audit_are_atomic(self):
        with SecurityRepository(":memory:") as repo:
            repo.create_approval(
                request_id="atomic", requester_id="requester", action="file.write",
                resource_id="doc-1", expires_at=EXPIRY, now=NOW,
            )
            repo.append_audit(
                event_id="duplicate", timestamp=NOW, actor_id="other",
                action="test", outcome="success", reason_code="seed",
            )
            with self.assertRaises(ValueError):
                repo.decide(
                    "atomic", approver_id="reviewer", decision="approved",
                    decided_at=NOW, now=NOW, audit_event_id="duplicate",
                    audit_timestamp=NOW,
                )
            self.assertEqual(repo.get_approval("atomic").status, "pending")
            self.assertEqual(len(repo.list_audit()), 1)
            repo.decide(
                "atomic", approver_id="reviewer", decision="approved",
                decided_at=NOW, now=NOW, audit_event_id="atomic-decision",
                audit_timestamp=NOW,
            )
            self.assertEqual(repo.get_approval("atomic").status, "approved")
            self.assertEqual(len(repo.list_audit()), 2)

    def test_audit_limit_is_validated(self):
        with SecurityRepository(":memory:") as repo:
            with self.assertRaises(ValueError):
                repo.list_audit(limit=0)
            with self.assertRaises(ValueError):
                repo.list_audit(limit=True)


if __name__ == "__main__":
    unittest.main()
