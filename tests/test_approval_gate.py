from datetime import datetime, timedelta, timezone
import unittest
from saada.approvals import ApprovalStore
from saada.approval_gate import ApprovalGate


class ApprovalGateTests(unittest.TestCase):
    def setUp(self):
        self.store = ApprovalStore()
        self.verified = {"reviewer-1"}
        self.gate = ApprovalGate(self.store, lambda identity, role: role == "security_reviewer" and identity in self.verified)

    def tearDown(self):
        self.store.close()

    def approval(self, reviewer="reviewer-1"):
        return self.gate.issue(role="security_reviewer", reviewer_id=reviewer,
            subject="service-1", action="deploy", resource="staging",
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=2))

    def test_requires_trusted_reviewer_and_exact_single_use_approval(self):
        item = self.approval()
        self.assertFalse(self.gate.authorize(role="operator", reviewer_id="reviewer-1", subject="service-1",
            action="deploy", resource="staging", approval_id=item.approval_id).allowed)
        self.assertFalse(self.gate.authorize(role="security_reviewer", reviewer_id="unknown", subject="service-1",
            action="deploy", resource="staging", approval_id=item.approval_id).allowed)
        self.assertFalse(self.gate.authorize(role="security_reviewer", reviewer_id="reviewer-1", subject="service-1",
            action="deploy", resource="production", approval_id=item.approval_id).allowed)
        self.assertTrue(self.gate.authorize(role="security_reviewer", reviewer_id="reviewer-1", subject="service-1",
            action="deploy", resource="staging", approval_id=item.approval_id).allowed)
        self.assertFalse(self.gate.authorize(role="security_reviewer", reviewer_id="reviewer-1", subject="service-1",
            action="deploy", resource="staging", approval_id=item.approval_id).allowed)

    def test_approval_bound_to_reviewer(self):
        item = self.approval()
        self.verified.add("reviewer-2")
        self.assertFalse(self.gate.authorize(role="security_reviewer", reviewer_id="reviewer-2", subject="service-1",
            action="deploy", resource="staging", approval_id=item.approval_id).allowed)

    def test_verifier_exception_fails_closed(self):
        gate = ApprovalGate(self.store, lambda *_: (_ for _ in ()).throw(RuntimeError("secret")))
        item = self.approval()
        decision = gate.authorize(role="security_reviewer", reviewer_id="reviewer-1", subject="service-1",
            action="deploy", resource="staging", approval_id=item.approval_id)
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.reason, "reviewer_identity_not_verified")

    def test_unverified_reviewer_cannot_issue_approval(self):
        with self.assertRaisesRegex(PermissionError, "reviewer_identity_not_verified"):
            self.gate.issue(role="security_reviewer", reviewer_id="unknown",
                subject="service-1", action="deploy", resource="staging",
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=2))

    def test_gate_requires_verifier_at_construction(self):
        with self.assertRaisesRegex(ValueError, "trusted_reviewer_verifier_required"):
            ApprovalGate(self.store, None)

    def test_unknown_sensitive_action_is_denied(self):
        item = self.approval()
        decision = self.gate.authorize(role="security_reviewer", reviewer_id="reviewer-1", subject="service-1",
            action="unknown_external_action", resource="staging", approval_id=item.approval_id)
        self.assertFalse(decision.allowed)


if __name__ == "__main__":
    unittest.main()
