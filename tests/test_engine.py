"""Tests for bounded, fail-closed multi-engine orchestration."""

import unittest

from saada.engine import (
    EngineError, EngineOutcome, EngineRegistry, EngineRequest, EngineResponse,
    MultiEngineOrchestrator, NoEngineAvailable,
)


class FakeEngine:
    def __init__(self, engine_id, output, priority=1, capabilities=None, error=False):
        self.engine_id = engine_id
        self.output = output
        self.priority = priority
        self.capabilities = frozenset(capabilities or {"analysis"})
        self.error = error

    def analyze(self, request):
        if self.error:
            raise RuntimeError("sensitive provider detail must not escape")
        return EngineResponse(self.engine_id, self.output, 0.8, ("test evidence",))


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.request = EngineRequest("req-1", "Assess design", "Review this design", "analysis")

    def test_registry_rejects_duplicate_and_orders_by_priority(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("low", "ok", 1))
        registry.register(FakeEngine("high", "ok", 5))
        self.assertEqual([e.engine_id for e in registry.candidates("analysis")],
                         ["high", "low"])
        with self.assertRaises(ValueError):
            registry.register(FakeEngine("high", "duplicate"))

    def test_missing_capability_fails_closed(self):
        with self.assertRaises(NoEngineAvailable):
            MultiEngineOrchestrator(EngineRegistry()).run(self.request)

    def test_agreement_returns_result(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("a", "Safe result", 2))
        registry.register(FakeEngine("b", " safe   result ", 1))
        outcome = MultiEngineOrchestrator(registry).run(
            self.request, max_engines=2, require_consensus=True
        )
        self.assertEqual(outcome.status, "completed")
        self.assertEqual(outcome.selected_output, "Safe result")

    def test_disagreement_requires_review_and_never_selects(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("a", "Answer A", 2))
        registry.register(FakeEngine("b", "Answer B", 1))
        outcome = MultiEngineOrchestrator(registry).run(self.request, max_engines=2)
        self.assertEqual(outcome.status, "needs_review")
        self.assertIsNone(outcome.selected_output)
        self.assertIn("engine_disagreement", outcome.warnings)

    def test_single_engine_cannot_satisfy_consensus(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("a", "Only answer"))
        outcome = MultiEngineOrchestrator(registry).run(
            self.request, require_consensus=True
        )
        self.assertEqual(outcome.status, "needs_review")
        self.assertIsNone(outcome.selected_output)

    def test_failed_engine_does_not_leak_exception(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("bad", "ignored", error=True))
        registry.register(FakeEngine("good", "Safe output"))
        outcome = MultiEngineOrchestrator(registry).run(self.request, max_engines=2)
        self.assertEqual(outcome.status, "completed")
        self.assertIn("engine_failed:bad", outcome.warnings)
        self.assertNotIn("sensitive provider detail", repr(outcome))

    def test_all_engines_failed_is_non_success(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("bad", "ignored", error=True))
        outcome = MultiEngineOrchestrator(registry).run(self.request)
        self.assertEqual(outcome.status, "failed")
        self.assertIsNone(outcome.selected_output)

    def test_invalid_request_bounds_are_rejected(self):
        with self.assertRaises(ValueError):
            EngineRequest("r", "objective", "x" * 20001, "analysis")
        with self.assertRaises(ValueError):
            EngineRequest("r", "objective", "text", "analysis", max_output_chars=0)

    def test_engine_response_identity_is_checked(self):
        class Mismatch(FakeEngine):
            def analyze(self, request):
                return EngineResponse("other", "text")
        registry = EngineRegistry()
        registry.register(Mismatch("a", "text"))
        outcome = MultiEngineOrchestrator(registry).run(self.request)
        self.assertEqual(outcome.status, "failed")


if __name__ == "__main__":
    unittest.main()
