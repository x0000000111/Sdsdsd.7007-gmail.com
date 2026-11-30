"""Tests for SAADA's fail-closed action policy."""

import unittest

from saada.policy import evaluate_action


class PolicyTests(unittest.TestCase):
    def test_explicit_local_actions_are_allowed(self):
        for action in ("status.read", "audit.append", "task.create", "task.read", "task.transition", "task.plan"):
            with self.subTest(action=action):
                decision = evaluate_action(action)
                self.assertTrue(decision.allowed)
                self.assertEqual(decision.reason, "explicitly_allowed")

    def test_unknown_and_privileged_actions_are_denied(self):
        for action in (
            "cloud.iam.change",
            "cloud.deploy",
            "data.delete",
            "agent.execute",
            "anything.else",
        ):
            with self.subTest(action=action):
                decision = evaluate_action(action)
                self.assertFalse(decision.allowed)
                self.assertEqual(decision.reason, "not_allowlisted")

    def test_invalid_actions_are_denied(self):
        for action in ("", "   ", None):
            with self.subTest(action=action):
                decision = evaluate_action(action)
                self.assertFalse(decision.allowed)
                self.assertEqual(decision.reason, "invalid_action")


if __name__ == "__main__":
    unittest.main()
