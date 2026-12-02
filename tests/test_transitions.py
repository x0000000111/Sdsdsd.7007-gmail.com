import unittest

from saada.transitions import (
    InvalidTaskTransition,
    allowed_transitions,
    validate_transition,
)


class TaskTransitionTests(unittest.TestCase):
    def test_queued_transitions(self):
        self.assertEqual(allowed_transitions("queued"), {"running", "cancelled"})

    def test_running_transitions(self):
        self.assertEqual(
            allowed_transitions("running"),
            {"blocked", "succeeded", "failed", "cancelled"},
        )

    def test_blocked_can_resume_or_cancel(self):
        self.assertEqual(
            allowed_transitions("blocked"), {"queued", "running", "cancelled"}
        )

    def test_terminal_states_are_immutable(self):
        for state in ("succeeded", "failed", "cancelled"):
            self.assertEqual(allowed_transitions(state), set())
            with self.assertRaisesRegex(InvalidTaskTransition, "transition_not_allowed"):
                validate_transition(state, "queued")

    def test_invalid_current_or_next_state_fails_closed(self):
        with self.assertRaisesRegex(InvalidTaskTransition, "invalid_current_state"):
            allowed_transitions("unknown")
        with self.assertRaisesRegex(InvalidTaskTransition, "invalid_next_state"):
            validate_transition("queued", "unknown")

    def test_same_state_is_not_a_transition(self):
        with self.assertRaisesRegex(InvalidTaskTransition, "transition_not_allowed"):
            validate_transition("running", "running")


if __name__ == "__main__":
    unittest.main()
