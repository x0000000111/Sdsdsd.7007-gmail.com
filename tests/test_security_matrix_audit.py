"""Tests for SAADA's read-only AST security-matrix audit."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "saada_security_matrix_audit.py"
SPEC = importlib.util.spec_from_file_location("saada_security_matrix_audit", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

POLICY = '''
ROLE_ACTIONS = {
    "reader": frozenset({"status", "list_tasks", "get_task", "inspect"}),
    "operator": frozenset({"status", "list_tasks", "get_task", "inspect", "create_task", "transition_task"}),
    "security_reviewer": frozenset({"status", "list_tasks", "get_task", "inspect", "review_security"}),
    "tenant_admin": frozenset({"status", "list_tasks", "get_task", "inspect", "create_task", "transition_task"}),
}
SENSITIVE_ACTIONS = frozenset({"deploy", "change_iam", "change_billing", "delete_data", "external_write"})
'''

TRANSITIONS = '''
TASK_STATES = frozenset({"queued", "running", "blocked", "succeeded", "failed", "cancelled"})
_ALLOWED_TRANSITIONS = {
    "queued": frozenset({"running", "cancelled"}),
    "running": frozenset({"blocked", "succeeded", "failed", "cancelled"}),
    "blocked": frozenset({"queued", "running", "cancelled"}),
    "succeeded": frozenset(),
    "failed": frozenset(),
    "cancelled": frozenset(),
}
'''

MEMBERSHIP = '''
ROLES = ("reader", "operator", "security_reviewer", "tenant_admin")
'''


class SecurityMatrixAuditTests(unittest.TestCase):
    def make_root(self, policy=POLICY, transitions=TRANSITIONS, membership=MEMBERSHIP):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        source = root / "src" / "saada"
        source.mkdir(parents=True)
        (source / "policy.py").write_text(policy, encoding="utf-8")
        (source / "transitions.py").write_text(transitions, encoding="utf-8")
        (source / "membership.py").write_text(membership, encoding="utf-8")
        self.addCleanup(temp.cleanup)
        return root

    def test_expected_security_matrices_are_consistent(self):
        result = MODULE.audit(self.make_root())
        self.assertEqual(result["decision"], "STATIC_MATRIX_CONSISTENT")
        self.assertEqual(result["findings"], [])

    def test_sensitive_action_grant_is_blocked(self):
        policy = POLICY.replace('\"operator\": frozenset({', '\"operator\": frozenset({\"deploy\", ', 1)
        result = MODULE.audit(self.make_root(policy=policy))
        self.assertEqual(result["decision"], "GAPS_DETECTED")
        self.assertIn("sensitive_role_grant", {item["check"] for item in result["findings"]})

    def test_terminal_state_mutability_is_blocked(self):
        transitions = TRANSITIONS.replace('"succeeded": frozenset(),', '"succeeded": frozenset({"queued"}),')
        result = MODULE.audit(self.make_root(transitions=transitions))
        self.assertIn("terminal_state_mutable", {item["check"] for item in result["findings"]})

    def test_missing_role_name_is_reviewed(self):
        result = MODULE.audit(self.make_root(membership=MEMBERSHIP.replace('"operator", ', "")))
        self.assertIn("membership_policy_role_drift", {item["check"] for item in result["findings"]})

    def test_unsupported_ast_expression_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "unsafe.py"
            path.write_text("VALUE = __import__('os')", encoding="utf-8")
            values = MODULE.assignments(path)
        self.assertNotIn("VALUE", values)


if __name__ == "__main__":
    unittest.main()
