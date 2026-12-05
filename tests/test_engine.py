import unittest
from saada.engine import EngineRegistry, EngineRequest, EngineResponse, MultiEngineOrchestrator, NoEngineAvailable


class FakeEngine:
    def __init__(self, engine_id, output, priority=1, independence_key=None, error=False):
        self.engine_id, self.output, self.priority = engine_id, output, priority
        self.capabilities = frozenset({"analysis"})
        self.independence_key = independence_key or engine_id
        self.error = error

    def analyze(self, request):
        if self.error:
            raise RuntimeError("secret provider detail")
        return EngineResponse(self.engine_id, self.output, 0.8, ("test evidence",), (), self.independence_key)


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.request = EngineRequest("req-1", "Assess", "Review", "analysis")

    def test_priority_and_duplicate_registration(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("low", "ok", 1))
        registry.register(FakeEngine("high", "ok", 5))
        self.assertEqual([x.engine_id for x in registry.candidates("analysis")], ["high", "low"])
        with self.assertRaises(ValueError):
            registry.register(FakeEngine("high", "again"))

    def test_missing_capability_fails_closed(self):
        with self.assertRaises(NoEngineAvailable):
            MultiEngineOrchestrator(EngineRegistry()).run(self.request)

    def test_independent_consensus(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("a", "same", 2, "provider-a:model-1"))
        registry.register(FakeEngine("b", "same", 1, "provider-b:model-2"))
        result = MultiEngineOrchestrator(registry).run(self.request, require_consensus=True)
        self.assertEqual(result.status, "completed")

    def test_same_independence_key_cannot_claim_consensus(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("a", "same", 2, "same-backend"))
        registry.register(FakeEngine("b", "same", 1, "same-backend"))
        result = MultiEngineOrchestrator(registry).run(self.request, require_consensus=True)
        self.assertEqual(result.status, "needs_review")
        self.assertIsNone(result.selected_output)
        self.assertIn("independent_confirmation_unavailable", result.warnings)

    def test_disagreement_needs_human_review(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("a", "answer A", 2))
        registry.register(FakeEngine("b", "answer B", 1))
        result = MultiEngineOrchestrator(registry).run(self.request)
        self.assertEqual(result.status, "needs_review")
        self.assertIsNone(result.selected_output)

    def test_provider_failure_is_redacted(self):
        registry = EngineRegistry()
        registry.register(FakeEngine("bad", "ignored", error=True))
        result = MultiEngineOrchestrator(registry).run(self.request)
        self.assertEqual(result.status, "failed")
        self.assertNotIn("secret provider detail", repr(result))

    def test_timeout_configuration_is_bounded(self):
        with self.assertRaisesRegex(ValueError, "timeout_must_be_between"):
            EngineRequest("r", "o", "i", "analysis", timeout_seconds=0)

    def test_wrong_engine_identity_is_rejected(self):
        class Bad(FakeEngine):
            def analyze(self, request):
                return EngineResponse("other", "bad")
        registry = EngineRegistry()
        registry.register(Bad("a", "bad"))
        self.assertEqual(MultiEngineOrchestrator(registry).run(self.request).status, "failed")


if __name__ == "__main__":
    unittest.main()
