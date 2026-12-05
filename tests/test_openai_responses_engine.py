import unittest
from types import SimpleNamespace
from saada.engine import EngineRequest
from saada.providers.openai_responses import OpenAIResponsesEngine


class FakeResponses:
    def __init__(self, output="answer"):
        self.output, self.calls = output, []
    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(output_text=self.output)


class FakeClient:
    def __init__(self, output="answer"):
        self.responses = FakeResponses(output)


class OpenAIAdapterTests(unittest.TestCase):
    def test_no_tools_no_storage_and_timeout(self):
        client = FakeClient()
        engine = OpenAIResponsesEngine(client=client, model="model-a", engine_id="a",
                                       capabilities=frozenset({"analysis"}), timeout_seconds=12)
        response = engine.analyze(EngineRequest("r", "objective", "input", "analysis", timeout_seconds=5))
        call = client.responses.calls[0]
        self.assertEqual(call["tools"], [])
        self.assertFalse(call["store"])
        self.assertEqual(call["timeout"], 5)
        self.assertEqual(response.independence_key, "openai:model-a")

    def test_invalid_output_rejected(self):
        engine = OpenAIResponsesEngine(client=FakeClient(""), model="m", engine_id="e",
                                       capabilities=frozenset({"analysis"}))
        with self.assertRaises(ValueError):
            engine.analyze(EngineRequest("r", "o", "i", "analysis"))


if __name__ == "__main__":
    unittest.main()
