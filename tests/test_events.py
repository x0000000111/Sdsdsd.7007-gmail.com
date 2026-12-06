import unittest

from saada.events import MAX_EVENT_BYTES, validate_event


class EventContractTests(unittest.TestCase):
    timestamp = "2026-12-06T00:00:00Z"

    def test_valid_status_event(self):
        event = validate_event("evt_1", "status",
                               {"state": "healthy", "summary": "All checks passed"},
                               self.timestamp)
        self.assertEqual(event["event"], "status")
        self.assertEqual(event["id"], "evt_1")

    def test_valid_alert_event(self):
        event = validate_event("evt-2", "alert",
                               {"severity": "warning", "code": "DISK_PRESSURE",
                                "summary": "Storage nearing configured limit"},
                               self.timestamp)
        self.assertEqual(event["data"]["severity"], "warning")

    def test_valid_heartbeat_has_empty_data(self):
        self.assertEqual(validate_event("hb1", "heartbeat", {}, self.timestamp)["data"], {})

    def test_unknown_event_type_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported_event_type"):
            validate_event("evt1", "command", {}, self.timestamp)

    def test_invalid_event_ids_are_rejected(self):
        for event_id in ("", "has space", "../foreign", "x" * 129):
            with self.subTest(event_id=event_id):
                with self.assertRaisesRegex(ValueError, "invalid_event_id"):
                    validate_event(event_id, "heartbeat", {}, self.timestamp)

    def test_non_utc_timestamp_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "event_timestamp_must_be_utc_rfc3339"):
            validate_event("evt1", "heartbeat", {}, "2026-12-06T03:00:00+03:00")

    def test_malformed_timestamp_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid_event_timestamp"):
            validate_event("evt1", "heartbeat", {}, "2026-99-99T00:00:00Z")

    def test_non_object_data_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "event_data_must_be_object"):
            validate_event("evt1", "heartbeat", [], self.timestamp)

    def test_heartbeat_rejects_payload(self):
        with self.assertRaisesRegex(ValueError, "heartbeat_data_must_be_empty"):
            validate_event("evt1", "heartbeat", {"message": "hello"}, self.timestamp)

    def test_status_rejects_unknown_fields(self):
        with self.assertRaisesRegex(ValueError, "unsupported_status_field"):
            validate_event("evt1", "status",
                           {"state": "healthy", "summary": "ok", "owner": "other"},
                           self.timestamp)

    def test_alert_severity_and_code_are_validated(self):
        with self.assertRaisesRegex(ValueError, "invalid_alert_severity"):
            validate_event("evt1", "alert",
                           {"severity": "urgent", "code": "BAD", "summary": "Alert"},
                           self.timestamp)
        with self.assertRaisesRegex(ValueError, "invalid_alert_code"):
            validate_event("evt1", "alert",
                           {"severity": "critical", "code": "bad code", "summary": "Alert"},
                           self.timestamp)

    def test_sensitive_fields_are_rejected_recursively(self):
        with self.assertRaisesRegex(ValueError, "sensitive_event_field_not_allowed"):
            validate_event("evt1", "status",
                           {"state": "healthy", "summary": "ok",
                            "nested": {"access_token": "do-not-send"}},
                           self.timestamp)

    def test_summary_is_required_and_bounded(self):
        with self.assertRaisesRegex(ValueError, "invalid_event_summary"):
            validate_event("evt1", "status", {"state": "healthy", "summary": " "},
                           self.timestamp)
        with self.assertRaisesRegex(ValueError, "invalid_event_summary"):
            validate_event("evt1", "status",
                           {"state": "healthy", "summary": "x" * 241}, self.timestamp)

    def test_serialized_event_size_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "event_exceeds_size_limit"):
            validate_event("evt1", "status",
                           {"state": "healthy", "summary": "ok"},
                           self.timestamp, max_bytes=10)

    def test_non_json_values_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "event_data_must_be_json_serializable"):
            validate_event("evt1", "status",
                           {"state": "healthy", "summary": object()}, self.timestamp)


    def test_unhashable_event_type_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unsupported_event_type"):
            validate_event("evt1", [], {}, self.timestamp)

    def test_unhashable_status_and_severity_values_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid_status_state"):
            validate_event("evt1", "status",
                           {"state": [], "summary": "ok"}, self.timestamp)
        with self.assertRaisesRegex(ValueError, "invalid_alert_severity"):
            validate_event("evt2", "alert",
                           {"severity": {}, "code": "ALERT", "summary": "ok"},
                           self.timestamp)


if __name__ == "__main__":
    unittest.main()
