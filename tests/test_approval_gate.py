from datetime import datetime, timedelta, timezone
import unittest

from saada.approvals import ApprovalStore
from saada.approval_gate import ApprovalGate


class ApprovalGateTests(unittest.TestCase):
    def test_gate_requires_reviewer_and_exact_single_use_approval(self):
        store = ApprovalStore()
        approval = store.issue(subject="svc-1", action="deploy", resource="staging",
                               approved_by="human-1",
                               expires_at=datetime.now(timezone.utc) + timedelta(minutes=2))
        gate = ApprovalGate(store)
        denied = gate.authorize(role="operator", reviewer_id="human-1", subject="svc-1", action="deploy",
                                resource="staging", approval_id=approval.approval_id)
        self.assertFalse(denied.allowed)
        wrong_resource = gate.authorize(role="security_reviewer", reviewer_id="human-1", subject="svc-1",
                                        action="deploy", resource="production",
                                        approval_id=approval.approval_id)
        self.assertFalse(wrong_resource.allowed)
        allowed = gate.authorize(role="security_reviewer", reviewer_id="human-1", subject="svc-1",
                                 action="deploy", resource="staging",
                                 approval_id=approval.approval_id)
        self.assertTrue(allowed.allowed)
        replay = gate.authorize(role="security_reviewer", reviewer_id="human-1", subject="svc-1",
                                action="deploy", resource="staging",
                                approval_id=approval.approval_id)
        self.assertFalse(replay.allowed)
        store.close()

    def test_approval_cannot_be_redeemed_by_a_different_reviewer(self):
        store = ApprovalStore()
        approval = store.issue(subject="svc-1", action="deploy", resource="staging",
                               approved_by="reviewer-a",
                               expires_at=datetime.now(timezone.utc) + timedelta(minutes=2))
        gate = ApprovalGate(store)
        denied = gate.authorize(role="security_reviewer", reviewer_id="reviewer-b",
                                subject="svc-1", action="deploy", resource="staging",
                                approval_id=approval.approval_id)
        self.assertFalse(denied.allowed)
        allowed = gate.authorize(role="security_reviewer", reviewer_id="reviewer-a",
                                 subject="svc-1", action="deploy", resource="staging",
                                 approval_id=approval.approval_id)
        self.assertTrue(allowed.allowed)
        store.close()

    def test_expired_approval_cannot_be_issued(self):
        store = ApprovalStore()
        with self.assertRaisesRegex(ValueError, "approval_expiry_must_be_in_future"):
            store.issue(subject="svc-1", action="deploy", resource="staging",
                        approved_by="human-1",
                        expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))
        store.close()

    def test_expired_approval_cannot_be_consumed(self):
        store = ApprovalStore()
        try:
            approval = store.issue(
                subject="svc-1", action="deploy", resource="staging",
                approved_by="reviewer-1",
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),
            )
            with store._lock:
                store.db.execute(
                    "UPDATE approvals SET expires_at=? WHERE approval_id=?",
                    ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(),
                     approval.approval_id),
                )
                store.db.commit()
            self.assertFalse(store.consume(
                approval.approval_id, subject="svc-1", action="deploy",
                resource="staging", approved_by="reviewer-1",
            ))
        finally:
            store.close()

    def test_approval_cannot_be_consumed_for_another_subject_or_action(self):
        store = ApprovalStore()
        try:
            approval = store.issue(
                subject="svc-1", action="deploy", resource="staging",
                approved_by="reviewer-1",
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=2),
            )
            self.assertFalse(store.consume(
                approval.approval_id, subject="svc-2", action="deploy",
                resource="staging", approved_by="reviewer-1",
            ))
            self.assertFalse(store.consume(
                approval.approval_id, subject="svc-1", action="delete_data",
                resource="staging", approved_by="reviewer-1",
            ))
            self.assertTrue(store.consume(
                approval.approval_id, subject="svc-1", action="deploy",
                resource="staging", approved_by="reviewer-1",
            ))
        finally:
            store.close()

    def test_self_approval_is_rejected_at_issue(self):
        store = ApprovalStore()
        with self.assertRaisesRegex(ValueError, "self_approval_forbidden"):
            store.issue(subject="same", action="deploy", resource="staging",
                        approved_by="same",
                        expires_at=datetime.now(timezone.utc) + timedelta(minutes=2))
        store.close()

    def test_whitespace_cannot_disguise_self_approval(self):
        store = ApprovalStore()
        with self.assertRaisesRegex(ValueError, "self_approval_forbidden"):
            store.issue(subject="human-1", action="deploy", resource="staging",
                        approved_by=" human-1 ",
                        expires_at=datetime.now(timezone.utc) + timedelta(minutes=2))
        store.close()

    def test_identifiers_are_canonicalized_for_storage_and_consumption(self):
        store = ApprovalStore()
        approval = store.issue(subject=" svc-1 ", action=" deploy ",
                               resource=" staging ", approved_by=" human-1 ",
                               expires_at=datetime.now(timezone.utc) + timedelta(minutes=2))
        self.assertTrue(store.consume(approval.approval_id, subject="svc-1",
                                      action="deploy", resource="staging", approved_by="human-1"))
        store.close()

    def test_naive_expiry_is_rejected(self):
        store = ApprovalStore()
        with self.assertRaisesRegex(ValueError, "timezone_aware_expiry_required"):
            store.issue(subject="svc-1", action="deploy", resource="staging",
                        approved_by="human-1", expires_at=datetime.now())
        store.close()


if __name__ == "__main__":
    unittest.main()
