"""Tests for the optional OpenAI Responses API adapter without network calls."""

import unittest
from types import SimpleNamespace

from saada.engine import EngineRequest
from saada.providers.openai_responses import OpenAIResponsesEngine


class FakeResponses:
    def __init__(self, output="model answer"):
        self.output = output
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(output_text=self.output)


class FakeClient:
    def __init__(self, output="model answer"):
        self.responses = FakeResponses(output)


class OpenAIResponsesEngineTests(unittest.TestCase):
    def test_calls_responses_api_without_tools_and_returns_unverified_output(self):
        client = FakeClient()
        engine = OpenAIResponsesEngine(
            client=client, model="example-model", engine_id="reasoner",
            capabilities=frozenset({"reasoning"}),
        )
        request = EngineRequest("req-1", "Assess", "Review this", "reasoning")
        result = engine.analyze(request)
        self.assertEqual(result.output, "model answer")
        self.assertEqual(result.confidence, 0.0)
        self.assertIn("model_confidence_not_calibrated", result.warnings)
        self.assertEqual(client.responses.calls[0]["tools"], [])
        self.assertEqual(client.responses.calls[0]["model"], "example-model")
        self.assertFalse(client.responses.calls[0]["store"])

    def test_context_is_included_in_model_input(self):
        client = FakeClient()
        engine = OpenAIResponsesEngine(
            client=client, model="model", engine_id="knowledge",
            capabilities=frozenset({"retrieval"}),
        )
        engine.analyze(EngineRequest(
            "req-2", "Summarize", "Input", "retrieval", context=("source A",)
        ))
        self.assertIn("source A", client.responses.calls[0]["input"])

    def test_rejects_missing_client_and_invalid_token_limit(self):
        with self.assertRaises(ValueError):
            OpenAIResponsesEngine(
                client=None, model="model", engine_id="x",
                capabilities=frozenset({"reasoning"}),
            )
        with self.assertRaises(ValueError):
            OpenAIResponsesEngine(
                client=FakeClient(), model="model", engine_id="x",
                capabilities=frozenset({"reasoning"}), max_output_tokens=0,
            )

    def test_rejects_empty_or_oversized_output(self):
        for output, limit in (("", 100), ("x" * 101, 100)):
            engine = OpenAIResponsesEngine(
                client=FakeClient(output), model="model", engine_id="x",
                capabilities=frozenset({"reasoning"}),
            )
            request = EngineRequest(
                "req", "objective", "input", "reasoning", max_output_chars=limit
            )
            with self.assertRaises(ValueError):
                engine.analyze(request)


if __name__ == "__main__":
    unittest.main()
