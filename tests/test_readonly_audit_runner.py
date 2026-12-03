"""Unit tests for the consolidated read-only audit runner.

These tests use temporary files and mocked subprocess calls. They do not run
SAADA audits, access the network, or require third-party packages.
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_saada_readonly_audits.py"
SPEC = importlib.util.spec_from_file_location("saada_audit_runner", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class AuditRunnerTests(unittest.TestCase):
    def make_root(self):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        for relative in MODULE.AUDITS:
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("# test stub\\n", encoding="utf-8")
        return temp, root

    def test_missing_script_is_reported_without_subprocess(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(MODULE.sys, "argv", ["runner", "--root", directory]):
                with patch.object(MODULE.subprocess, "run") as run:
                    with patch("builtins.print") as output:
                        code = MODULE.main()
            self.assertEqual(code, 1)
            run.assert_not_called()
            report = json.loads(output.call_args.args[0])
            self.assertEqual(report["decision"], "GAPS_DETECTED")
            self.assertEqual(len(report["audits"]), len(MODULE.AUDITS))

    def test_successful_static_audits_produce_static_only_decision(self):
        temp, root = self.make_root()
        self.addCleanup(temp.cleanup)
        completed = type("Completed", (), {"returncode": 0, "stdout": '{"decision":"STATIC"}', "stderr": ""})()
        with patch.object(MODULE.sys, "argv", ["runner", "--root", str(root)]):
            with patch.object(MODULE.subprocess, "run", return_value=completed) as run:
                with patch("builtins.print") as output:
                    code = MODULE.main()
        self.assertEqual(code, 0)
        self.assertEqual(run.call_count, len(MODULE.AUDITS))
        report = json.loads(output.call_args.args[0])
        self.assertEqual(report["decision"], "STATIC_CHECKS_ONLY")
        self.assertTrue(all(item["result"] == {"decision": "STATIC"} for item in report["audits"]))

    def test_nonzero_audit_exit_is_propagated_as_gap(self):
        temp, root = self.make_root()
        self.addCleanup(temp.cleanup)
        completed = type("Completed", (), {"returncode": 1, "stdout": '{"decision":"GAPS_DETECTED"}', "stderr": "gap"})()
        with patch.object(MODULE.sys, "argv", ["runner", "--root", str(root)]):
            with patch.object(MODULE.subprocess, "run", return_value=completed):
                with patch("builtins.print") as output:
                    code = MODULE.main()
        self.assertEqual(code, 1)
        report = json.loads(output.call_args.args[0])
        self.assertEqual(report["decision"], "GAPS_DETECTED")

    def test_timeout_is_recorded_and_runner_continues(self):
        temp, root = self.make_root()
        self.addCleanup(temp.cleanup)
        completed = type("Completed", (), {"returncode": 0, "stdout": "{}", "stderr": ""})()
        side_effects = [MODULE.subprocess.TimeoutExpired("audit", 30)] + [completed] * (len(MODULE.AUDITS) - 1)
        with patch.object(MODULE.sys, "argv", ["runner", "--root", str(root)]):
            with patch.object(MODULE.subprocess, "run", side_effect=side_effects):
                with patch("builtins.print") as output:
                    code = MODULE.main()
        self.assertEqual(code, 1)
        report = json.loads(output.call_args.args[0])
        self.assertEqual(report["audits"][0]["exit_code"], 124)
        self.assertEqual(len(report["audits"]), len(MODULE.AUDITS))


if __name__ == "__main__":
    unittest.main()
