"""Tests for the local SAADA coordinator entry point."""

import unittest

from saada.coordinator import coordinate
from saada.tasks import create_task


class CoordinatorTests(unittest.TestCase):
    def test_coordinate_returns_objective_and_dependency_aware_plan(self):
        first = create_task(task_id="first", title="First", priority=2)
        second = create_task(task_id="second", title="Second", priority=5)

        result = coordinate(
            "Deliver a tested feature",
            [first, second],
            {"second": ["first"]},
        )

        self.assertEqual(result.objective, "Deliver a tested feature")
        self.assertEqual(
            [task.task_id for task in result.plan.ready], ["first"]
        )
        self.assertEqual(
            [task.task_id for task in result.plan.waiting], ["second"]
        )

    def test_objective_is_validated_and_normalized(self):
        task = create_task(task_id="one", title="One")
        result = coordinate("  Build safely  ", [task])
        self.assertEqual(result.objective, "Build safely")

        for invalid in ("", "   ", None, 42):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    coordinate(invalid, [task])

    def test_objective_length_is_bounded(self):
        task = create_task(task_id="one", title="One")
        with self.assertRaises(ValueError):
            coordinate("x" * 1001, [task])


if __name__ == "__main__":
    unittest.main()
