import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "saada_ai_bridge.py"
SPEC = importlib.util.spec_from_file_location("saada_ai_bridge", MODULE_PATH)
bridge = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bridge)


class BridgeSafetyTests(unittest.TestCase):
    def test_external_calls_are_disabled_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.getcwd()
            os.chdir(tmp)
            try:
                with patch.object(bridge, "PROMPT", "safe test"), patch.object(bridge, "ENABLED", False), patch.object(bridge, "call_openai", side_effect=AssertionError("network call attempted")), patch.object(bridge, "call_gemini", side_effect=AssertionError("network call attempted")):
                    self.assertEqual(bridge.main(), 0)
                report = json.loads(Path("saada-ai-bridge-results.json").read_text())
            finally:
                os.chdir(old)
        self.assertFalse(report["external_calls_enabled"])
        self.assertEqual(report["results"]["gemini"]["status"], "disabled")
        self.assertNotIn("prompt", report)

    def test_prompt_is_not_written_to_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.getcwd()
            os.chdir(tmp)
            try:
                with patch.object(bridge, "PROMPT", "private test prompt"), patch.object(bridge, "ENABLED", False):
                    self.assertEqual(bridge.main(), 0)
                contents = Path("saada-ai-bridge-results.json").read_text()
                self.assertNotIn("private test prompt", contents)
            finally:
                os.chdir(old)

    def test_prompt_length_is_limited(self):
        with patch.object(bridge, "PROMPT", "x" * 8001):
            self.assertEqual(bridge.main(), 2)


if __name__ == "__main__":
    unittest.main()
