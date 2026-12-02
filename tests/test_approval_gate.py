from datetime import datetime, timedelta, timezone
import unittest

from saada.approvals import ApprovalStore
from saada.approval_gate import ApprovalGate


class TokenVerifier:
    def verify(self, token):
        identities = {
            "reviewer-a": {"sub": "reviewer-a", "saada_role": "security_reviewer"},
            "reviewer-b": {"sub": "reviewer-b", "saada_role": "security_reviewer"},
            "operator": {"sub": "operator", "saada_role": "operator"},
        }
        if token == "provider-error":
            raise RuntimeError("identity provider unavailable")
        if token not in identities:
            raise ValueError("invalid token")
        return identities[token]


class ApprovalGateTests(unittest.TestCase):
    def setUp(self):
        self.store = ApprovalStore(identity_verifier=TokenVerifier())
        self.gate = ApprovalGate(self.store)
        self.expiry = datetime.now(timezone.utc) + timedelta(minutes=2)

    def tearDown(self):
        self.store.close()

    def issue(self, subject="svc-1", action="deploy", resource="staging",
              reviewer_token="reviewer-a", expires_at=None):
        return self.store.issue(
            subject=subject, action=action, resource=resource,
            reviewer_token=reviewer_token, expires_at=expires_at or self.expiry,
        )

    def test_gate_requires_verified_reviewer_and_exact_single_use_approval(self):
        approval = self.issue()
        self.assertFalse(self.gate.authorize(
            reviewer_token="operator", subject="svc-1", action="deploy",
            resource="staging", approval_id=approval.approval_id,
        ).allowed)
        self.assertFalse(self.gate.authorize(
            reviewer_token="reviewer-a", subject="svc-1", action="deploy",
            resource="production", approval_id=approval.approval_id,
        ).allowed)
        self.assertTrue(self.gate.authorize(
            reviewer_token="reviewer-a", subject="svc-1", action="deploy",
            resource="staging", approval_id=approval.approval_id,
        ).allowed)
        self.assertFalse(self.gate.authorize(
            reviewer_token="reviewer-a", subject="svc-1", action="deploy",
            resource="staging", approval_id=approval.approval_id,
        ).allowed)

    def test_arbitrary_reviewer_identity_cannot_be_supplied(self):
        with self.assertRaises(TypeError):
            self.store.issue(
                subject="svc-1", action="deploy", resource="staging",
                approved_by="attacker", expires_at=self.expiry,
            )
        approval = self.issue()
        self.assertFalse(self.gate.authorize(
            reviewer_token="reviewer-b", subject="svc-1", action="deploy",
            resource="staging", approval_id=approval.approval_id,
        ).allowed)

    def test_missing_or_invalid_verifier_fails_closed(self):
        with self.assertRaisesRegex(PermissionError, "verified_reviewer_identity_required"):
            ApprovalStore().issue(
                subject="svc-1", action="deploy", resource="staging",
                reviewer_token="reviewer-a", expires_at=self.expiry,
            )
        with self.assertRaisesRegex(PermissionError, "security_reviewer_role_required"):
            self.issue(reviewer_token="operator")

    def test_identity_provider_exception_fails_closed(self):
        approval = self.issue()
        decision = self.gate.authorize(
            reviewer_token="provider-error", subject="svc-1", action="deploy",
            resource="staging", approval_id=approval.approval_id,
        )
        self.assertFalse(decision.allowed)

    def test_expired_approval_cannot_be_issued(self):
        with self.assertRaisesRegex(ValueError, "approval_expiry_must_be_in_future"):
            self.issue(expires_at=datetime.now(timezone.utc) - timedelta(seconds=1))

    def test_naive_expiry_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "timezone_aware_expiry_required"):
            self.issue(expires_at=datetime.now())

    def test_self_approval_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "self_approval_forbidden"):
            self.issue(subject="reviewer-a")


if __name__ == "__main__":
    unittest.main()
