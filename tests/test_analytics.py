"""Tests for privacy-preserving aggregate task statistics."""

import unittest

from saada.analytics import summarize_tasks


class AnalyticsTests(unittest.TestCase):
    def test_empty_dataset_has_zeroed_stable_buckets(self):
        result = summarize_tasks([])
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["active"], 0)
        self.assertEqual(result["terminal"], 0)
        self.assertEqual(result["success_rate_percent"], 0.0)
        self.assertEqual(set(result["by_state"]), {
            "queued", "running", "blocked", "succeeded", "failed", "cancelled"
        })

    def test_aggregates_states_priorities_and_success_rate(self):
        rows = [
            {"state": "queued", "priority": "high", "title": "private title"},
            {"state": "running", "priority": "normal"},
            {"state": "succeeded", "priority": "high", "owner_subject": "secret-user"},
            {"state": "failed", "priority": "low"},
            {"state": "cancelled", "priority": "normal"},
        ]
        result = summarize_tasks(rows)
        self.assertEqual(result["total"], 5)
        self.assertEqual(result["active"], 2)
        self.assertEqual(result["terminal"], 3)
        self.assertEqual(result["succeeded"], 1)
        self.assertEqual(result["success_rate_percent"], 33.33)
        self.assertEqual(result["by_priority"], {"low": 1, "normal": 2, "high": 2})
        self.assertNotIn("owner_subject", str(result))
        self.assertNotIn("private title", str(result))

    def test_missing_priority_defaults_to_normal(self):
        result = summarize_tasks([{"state": "succeeded"}])
        self.assertEqual(result["by_priority"]["normal"], 1)

    def test_invalid_state_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "invalid_task_state"):
            summarize_tasks([{"state": "unknown"}])

    def test_invalid_priority_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "invalid_task_priority"):
            summarize_tasks([{"state": "queued", "priority": "urgent"}])

    def test_non_mapping_record_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "task_record_must_be_mapping"):
            summarize_tasks([None])

    def test_string_input_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "tasks_must_be_iterable_of_records"):
            summarize_tasks("not records")


if __name__ == "__main__":
    unittest.main()
