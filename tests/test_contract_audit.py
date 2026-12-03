"""Tests for SAADA's read-only OpenAPI/WSGI contract gap audit."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "saada_contract_audit.py"
SPEC = importlib.util.spec_from_file_location("saada_contract_audit", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class ContractAuditTests(unittest.TestCase):
    def make_root(self, contract: str, api: str):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        (root / "contracts").mkdir()
        (root / "src" / "saada").mkdir(parents=True)
        (root / "contracts" / "openapi.yaml").write_text(contract, encoding="utf-8")
        (root / "src" / "saada" / "api.py").write_text(api, encoding="utf-8")
        self.addCleanup(temp.cleanup)
        return root

    def test_openapi_paths_without_literal_routes_are_reported(self):
        root = self.make_root(
            "paths:\\n  /health/live:\\n  /v1/tasks:\\n",
            'if path == "/health":\\n    pass\\nif path != "/v1/tasks":\\n    pass\\n',
        )
        result = MODULE.audit(root)
        self.assertEqual(result["decision"], "GAPS_DETECTED")
        self.assertIn("/health/live", result["contract_paths_without_detected_route"])

    def test_legacy_api_envelope_and_missing_semantics_are_reported(self):
        root = self.make_root(
            "paths:\\n  /v1/tasks:\\n",
            'if path != "/v1/tasks":\\n    pass\\nreturn {"tasks": tasks}\\n',
        )
        result = MODULE.audit(root)
        self.assertTrue(result["semantic_checks"]["legacy_tasks_response_envelope_present"])
        self.assertFalse(result["semantic_checks"]["contract_items_envelope_present"])
        self.assertFalse(result["semantic_checks"]["contract_membership_resolver_integration_present"])
        self.assertIn("contract_items_envelope_present", result["gaps"])

    def test_missing_inputs_require_review(self):
        with tempfile.TemporaryDirectory() as directory:
            result = MODULE.audit(Path(directory))
        self.assertEqual(result["decision"], "REVIEW_REQUIRED")
        self.assertEqual(len(result["missing_inputs"]), 2)

    def test_route_extraction_is_limited_to_literal_comparisons(self):
        routes = MODULE.implemented_routes('path = "/health/live"')
        self.assertEqual(routes, set())


if __name__ == "__main__":
    unittest.main()
