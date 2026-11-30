"""Tests for one-time, in-memory approval records."""

import unittest

from saada.approvals import (
    consume_approval,
    create_approval_request,
    decide_approval,
)


NOW = "2026-11-30T12:00:00+00:00"
LATER = "2026-11-30T12:05:00+00:00"
EXPIRY = "2026-12-01T12:00:00+00:00"


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.request = create_approval_request(
            request_id="approval-1",
            requester_id="actor-a",
            action="cloud.resource.update",
            resource_id="project/demo",
            expires_at=EXPIRY,
            now=NOW,
        )

    def test_request_starts_pending_and_is_bound_to_target(self):
        self.assertEqual(self.request.status, "pending")
        self.assertEqual(self.request.action, "cloud.resource.update")
        self.assertEqual(self.request.resource_id, "project/demo")

    def test_request_rejects_invalid_or_excessive_expiry(self):
        with self.assertRaises(ValueError):
            create_approval_request(
                request_id="a", requester_id="u", action="x",
                resource_id="r", expires_at=NOW, now=NOW,
            )
        with self.assertRaises(ValueError):
            create_approval_request(
                request_id="a", requester_id="u", action="x",
                resource_id="r", expires_at="2026-12-08T12:00:01+00:00",
                now=NOW,
            )

    def test_self_approval_is_rejected_and_second_actor_can_approve(self):
        with self.assertRaises(ValueError):
            decide_approval(
                self.request, approver_id="actor-a", decision="approved",
                decided_at=LATER, now=LATER,
            )
        approved = decide_approval(
            self.request, approver_id="reviewer-b", decision="approved",
            decided_at=LATER, now=LATER,
        )
        self.assertEqual(approved.status, "approved")
        self.assertEqual(approved.approver_id, "reviewer-b")

    def test_rejection_is_terminal(self):
        rejected = decide_approval(
            self.request, approver_id="reviewer-b", decision="rejected",
            decided_at=LATER, now=LATER,
        )
        self.assertEqual(rejected.status, "rejected")
        with self.assertRaises(ValueError):
            decide_approval(
                rejected, approver_id="reviewer-c", decision="approved",
                decided_at=LATER, now=LATER,
            )

    def test_expired_request_cannot_be_approved(self):
        with self.assertRaises(ValueError):
            decide_approval(
                self.request, approver_id="reviewer-b", decision="approved",
                decided_at="2026-12-02T12:00:00+00:00",
                now="2026-12-02T12:00:00+00:00",
            )

    def test_approval_must_match_and_can_only_be_consumed_once(self):
        approved = decide_approval(
            self.request, approver_id="reviewer-b", decision="approved",
            decided_at=LATER, now=LATER,
        )
        with self.assertRaises(ValueError):
            consume_approval(
                approved, action="cloud.resource.delete",
                resource_id="project/demo", consumed_at=LATER, now=LATER,
            )
        consumed = consume_approval(
            approved, action="cloud.resource.update",
            resource_id="project/demo", consumed_at=LATER, now=LATER,
        )
        self.assertEqual(consumed.status, "consumed")
        with self.assertRaises(ValueError):
            consume_approval(
                consumed, action="cloud.resource.update",
                resource_id="project/demo", consumed_at=LATER, now=LATER,
            )

    def test_approval_cannot_be_consumed_after_expiry(self):
        approved = decide_approval(
            self.request, approver_id="reviewer-b", decision="approved",
            decided_at=LATER, now=LATER,
        )
        with self.assertRaises(ValueError):
            consume_approval(
                approved, action="cloud.resource.update",
                resource_id="project/demo",
                consumed_at="2026-12-02T12:00:00+00:00",
                now="2026-12-02T12:00:00+00:00",
            )


if __name__ == "__main__":
    unittest.main()
