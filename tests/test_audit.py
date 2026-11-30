"""Tests for SAADA's privacy-conscious audit event contract."""

import unittest

from saada.audit import audit_payload, create_audit_event


class AuditEventTests(unittest.TestCase):
    def test_event_is_json_compatible_and_has_only_approved_fields(self):
        event = create_audit_event(
            event_id="evt-001",
            timestamp="2026-11-30T00:00:00Z",
            actor_id="principal-001",
            action="cloud.deploy",
            outcome="denied",
            reason_code="not_allowlisted",
        )
        payload = audit_payload(event)
        self.assertEqual(payload["outcome"], "denied")
        self.assertEqual(set(payload), {
            "event_id", "timestamp", "actor_id",
            "action", "outcome", "reason_code",
        })
        self.assertNotIn("token", payload)
        self.assertNotIn("email", payload)

    def test_empty_and_oversized_fields_are_rejected(self):
        base = {
            "event_id": "evt-002",
            "timestamp": "2026-11-30T00:00:00Z",
            "actor_id": "principal-001",
            "action": "status.read",
            "outcome": "success",
            "reason_code": "explicitly_allowed",
        }
        for field, value in (("actor_id", ""), ("reason_code", "x" * 201)):
            with self.subTest(field=field):
                args = dict(base)
                args[field] = value
                with self.assertRaises(ValueError):
                    create_audit_event(**args)

    def test_timestamp_must_be_valid_and_timezone_aware(self):
        base = {
            "event_id": "evt-004",
            "timestamp": "2026-11-30T00:00:00Z",
            "actor_id": "principal-001",
            "action": "status.read",
            "outcome": "success",
            "reason_code": "explicitly_allowed",
        }
        for timestamp in ("not-a-date", "2026-11-30T00:00:00"):
            with self.subTest(timestamp=timestamp):
                args = dict(base)
                args["timestamp"] = timestamp
                with self.assertRaises(ValueError):
                    create_audit_event(**args)

    def test_unknown_outcome_is_rejected(self):
        with self.assertRaises(ValueError):
            create_audit_event(
                event_id="evt-003",
                timestamp="2026-11-30T00:00:00Z",
                actor_id="principal-001",
                action="status.read",
                outcome="maybe",
                reason_code="unknown",
            )


if __name__ == "__main__":
    unittest.main()
