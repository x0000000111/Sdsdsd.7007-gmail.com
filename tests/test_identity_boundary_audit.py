"""Tests for SAADA's read-only identity-boundary source audit."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "saada_identity_boundary_audit.py"
SPEC = importlib.util.spec_from_file_location("saada_identity_audit", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class IdentityBoundaryAuditTests(unittest.TestCase):
    def make_root(self, api: str, membership: str):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        source = root / "src" / "saada"
        source.mkdir(parents=True)
        (source / "api.py").write_text(api, encoding="utf-8")
        (source / "membership.py").write_text(membership, encoding="utf-8")
        self.addCleanup(temp.cleanup)
        return root

    def test_legacy_role_claim_is_blocked(self):
        root = self.make_root(
            'role = claims.get("saada_role")\n',
            'raise MembershipResolutionError("active_membership_not_unambiguous")\n',
        )
        result = MODULE.audit(root)
        names = {item["check"] for item in result["findings"]}
        self.assertEqual(result["decision"], "GAPS_DETECTED")
        self.assertIn("legacy_token_role_authorization", names)

    def test_missing_source_is_review_required(self):
        with tempfile.TemporaryDirectory() as directory:
            result = MODULE.audit(Path(directory))
        self.assertEqual(result["decision"], "REVIEW_REQUIRED")
        self.assertEqual(len(result["missing_inputs"]), 2)

    def test_membership_resolver_source_markers_are_detected(self):
        api = '''
_identity_verifier.verify(token)
claims.get("iss")
claims.get("aud")
claims.get("sub")
ActiveMembershipResolver
"role" in payload
'''
        membership = '''
self._lookup_active(subject)
active_membership_not_unambiguous
'''
        root = self.make_root(api, membership)
        result = MODULE.audit(root)
        self.assertTrue(all(result["checks"].values()))
        self.assertEqual(result["decision"], "STATIC_IDENTITY_CHECKS_ONLY")

    def test_role_claim_absence_does_not_prove_runtime_security(self):
        root = self.make_root(
            'claims.get("iss")\nclaims.get("aud")\nclaims.get("sub")\n',
            'self._lookup_active(subject)\nactive_membership_not_unambiguous\n',
        )
        result = MODULE.audit(root)
        self.assertTrue(any(item["level"] == "BLOCK" for item in result["findings"]))
        self.assertTrue(result["limitations"])


if __name__ == "__main__":
    unittest.main()
