import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from saada.approvals import ApprovalStore
from saada.audit import AuditLog
from saada.connectors.base import ReadOnlyConnector
from saada.policy import is_allowed


class SecurityCoreTests(unittest.TestCase):
    def test_unknown_roles_and_actions_are_denied(self):
        self.assertFalse(is_allowed("owner", "deploy"))
        self.assertFalse(is_allowed("operator", "change_iam"))
        self.assertTrue(is_allowed("reader", "list_tasks"))

    def test_approval_is_exact_and_single_use(self):
        store = ApprovalStore()
        approval = store.issue(subject="user-1", action="deploy", resource="staging",
                               approved_by="reviewer-1",
                               expires_at=datetime.now(timezone.utc) + timedelta(minutes=2))
        self.assertFalse(store.consume(approval.approval_id, subject="user-1",
                                       action="deploy", resource="production", approved_by="reviewer-1"))
        self.assertTrue(store.consume(approval.approval_id, subject="user-1",
                                      action="deploy", resource="staging", approved_by="reviewer-1"))
        self.assertFalse(store.consume(approval.approval_id, subject="user-1",
                                       action="deploy", resource="staging", approved_by="reviewer-1"))
        store.close()

    def test_approval_can_be_consumed_only_once_under_concurrency(self):
        store = ApprovalStore()
        approval = store.issue(
            subject="service-1", action="external_write", resource="system-a",
            approved_by="reviewer-1",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),
        )
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(
                lambda _: store.consume(
                    approval.approval_id, subject="service-1",
                    action="external_write", resource="system-a",
                    approved_by="reviewer-1",
                ),
                range(20),
            ))
        self.assertEqual(sum(results), 1)
        store.close()

    def test_audit_chain_verifies(self):
        audit = AuditLog()
        audit.append(actor="user-1", action="inspect", resource="repo", outcome="allowed")
        audit.append(actor="user-1", action="deploy", resource="prod", outcome="denied")
        self.assertTrue(audit.verify())
        audit.close()

    def test_audit_verification_detects_event_tampering(self):
        audit = AuditLog()
        try:
            audit.append(actor="user-1", action="inspect", resource="repo", outcome="allowed")
            audit.append(actor="user-2", action="read", resource="tasks", outcome="allowed")
            self.assertTrue(audit.verify())
            with audit._lock:
                audit.db.execute(
                    "UPDATE audit_events SET outcome=? WHERE seq=1", ("forged",)
                )
                audit.db.commit()
            self.assertFalse(audit.verify())
        finally:
            audit.close()

    def test_audit_verification_detects_removed_middle_event(self):
        audit = AuditLog()
        try:
            for index in range(3):
                audit.append(
                    actor=f"user-{index}", action="inspect",
                    resource="repo", outcome="allowed"
                )
            self.assertTrue(audit.verify())
            with audit._lock:
                audit.db.execute("DELETE FROM audit_events WHERE seq=2")
                audit.db.commit()
            self.assertFalse(audit.verify())
        finally:
            audit.close()

    def test_audit_chain_remains_valid_under_concurrent_appends(self):
        audit = AuditLog()
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(
                lambda index: audit.append(
                    actor=f"user-{index}", action="inspect",
                    resource="repo", outcome="allowed"
                ),
                range(40),
            ))
        self.assertTrue(audit.verify())
        audit.close()

    def test_audit_rejects_empty_or_non_string_fields(self):
        audit = AuditLog()
        with self.assertRaisesRegex(ValueError, "audit_fields_required"):
            audit.append(actor="user-1", action=" ", resource="repo", outcome="allowed")
        with self.assertRaisesRegex(ValueError, "audit_fields_required"):
            audit.append(actor=None, action="inspect", resource="repo", outcome="allowed")
        self.assertTrue(audit.verify())
        audit.close()

    def test_connector_fails_closed_for_writes(self):
        connector = ReadOnlyConnector()
        self.assertEqual(connector.health()["mode"], "read_only")
        with self.assertRaises(PermissionError):
            connector.write("resource", {"value": 1})


if __name__ == "__main__":
    unittest.main()
