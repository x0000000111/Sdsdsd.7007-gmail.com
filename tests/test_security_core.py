import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from saada.approvals import ApprovalStore
from saada.audit import AuditLog
from saada.connectors.base import ReadOnlyConnector
from saada.policy import is_allowed


class TokenVerifier:
    def verify(self, token):
        if token == "reviewer":
            return {"sub": "reviewer-1", "saada_role": "security_reviewer"}
        raise ValueError("invalid token")


class SecurityCoreTests(unittest.TestCase):
    def test_unknown_roles_and_actions_are_denied(self):
        self.assertFalse(is_allowed("owner", "deploy"))
        self.assertFalse(is_allowed("operator", "change_iam"))
        self.assertTrue(is_allowed("reader", "list_tasks"))

    def test_approval_is_exact_and_single_use_under_concurrency(self):
        store = ApprovalStore(identity_verifier=TokenVerifier())
        try:
            approval = store.issue(
                subject="service-1", action="external_write", resource="system-a",
                reviewer_token="reviewer",
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),
            )
            with ThreadPoolExecutor(max_workers=8) as pool:
                results = list(pool.map(
                    lambda _: store.consume(
                        approval.approval_id, subject="service-1",
                        action="external_write", resource="system-a",
                        reviewer_token="reviewer",
                    ), range(20),
                ))
            self.assertEqual(sum(results), 1)
        finally:
            store.close()

    def test_audit_chain_verifies_and_hmac_protects_full_rewrite(self):
        key = b"k" * 32
        audit = AuditLog(integrity_key=key)
        try:
            audit.append(actor="user-1", action="inspect", resource="repo", outcome="allowed")
            audit.append(actor="user-1", action="deploy", resource="prod", outcome="denied")
            checkpoint = audit.db.execute(
                "SELECT event_hash FROM audit_events ORDER BY seq DESC LIMIT 1"
            ).fetchone()[0]
            self.assertTrue(audit.integrity_protected)
            self.assertTrue(audit.verify(expected_head_hash=checkpoint))
            # Simulate an attacker rebuilding the entire chain without the external key.
            audit.db.execute("UPDATE audit_events SET outcome='rewritten'")
            audit.db.commit()
            self.assertFalse(audit.verify())
            audit._integrity_key = b"x" * 32
            self.assertFalse(audit.verify())
            audit._integrity_key = key
            audit.db.execute("DELETE FROM audit_events")
            audit.db.commit()
            self.assertTrue(audit.verify())
            self.assertFalse(audit.verify(expected_head_hash=checkpoint))
        finally:
            audit.close()

    def test_unkeyed_audit_is_explicitly_not_hmac_protected(self):
        audit = AuditLog()
        try:
            self.assertFalse(audit.integrity_protected)
            audit.append(actor="user-1", action="inspect", resource="repo", outcome="allowed")
            self.assertTrue(audit.verify())
        finally:
            audit.close()

    def test_connector_fails_closed_for_writes(self):
        connector = ReadOnlyConnector()
        self.assertEqual(connector.health()["mode"], "read_only")
        with self.assertRaises(PermissionError):
            connector.write("resource", {"value": 1})


if __name__ == "__main__":
    unittest.main()
