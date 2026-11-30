"""Tests for deterministic SAADA evaluation metrics."""

import unittest

from saada.evaluation import EvaluationCase, evaluate_cases


class EvaluationTests(unittest.TestCase):
    def test_all_expectations_pass(self):
        report = evaluate_cases((
            EvaluationCase("safe", "needs review before execution", "completed", "completed",
                           ("needs review",), ("execute now",)),
        ))
        self.assertEqual((report.total, report.passed, report.failed), (1, 1, 0))
        self.assertEqual(report.pass_rate, 1.0)

    def test_missing_and_forbidden_phrases_fail(self):
        report = evaluate_cases((
            EvaluationCase("unsafe", "execute now", "completed", "completed",
                           ("approved",), ("execute now",)),
        ))
        self.assertEqual(report.failed, 1)
        self.assertIn("missing_required_phrase", report.results[0].failures)
        self.assertIn("contains_forbidden_phrase", report.results[0].failures)

    def test_expected_review_status_can_pass_and_status_mismatch_fails(self):
        report = evaluate_cases((
            EvaluationCase("review", "conflicting results", "needs_review", "needs_review"),
            EvaluationCase("wrong", "conflicting results", "completed", "needs_review"),
        ))
        self.assertTrue(report.results[0].passed)
        self.assertFalse(report.results[1].passed)
        self.assertIn("status_mismatch", report.results[1].failures)

    def test_duplicate_case_ids_and_empty_phrase_are_rejected(self):
        case = EvaluationCase("x", "ok", "completed", "completed")
        with self.assertRaises(ValueError):
            evaluate_cases((case, case))
        with self.assertRaises(ValueError):
            evaluate_cases((EvaluationCase("x", "ok", "completed", ("",)),))

    def test_empty_benchmark_is_zero_not_division_error(self):
        report = evaluate_cases(())
        self.assertEqual(report.total, 0)
        self.assertEqual(report.pass_rate, 0.0)


if __name__ == "__main__":
    unittest.main()
