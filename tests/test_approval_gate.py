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
        denied = gate.authorize(role="operator", subject="svc-1", action="deploy",
                                resource="staging", approval_id=approval.approval_id)
        self.assertFalse(denied.allowed)
        allowed = gate.authorize(role="security_reviewer", subject="svc-1",
                                 action="deploy", resource="staging",
                                 approval_id=approval.approval_id)
        self.assertTrue(allowed.allowed)
        replay = gate.authorize(role="security_reviewer", subject="svc-1",
                                action="deploy", resource="staging",
                                approval_id=approval.approval_id)
        self.assertFalse(replay.allowed)
        store.close()


if __name__ == "__main__":
    unittest.main()
