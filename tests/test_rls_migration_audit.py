"""Tests for SAADA's read-only PostgreSQL RLS migration audit."""
from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "saada_rls_migration_audit.py"
SPEC = importlib.util.spec_from_file_location("saada_rls_migration_audit", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)

MIGRATION = """
CREATE EXTENSION IF NOT EXISTS pgcrypto;
ALTER TABLE tenant_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_memberships FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_memberships_isolation ON tenant_memberships
 USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
        AND subject_id = current_setting('app.subject_id', true))
 WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
             AND subject_id = current_setting('app.subject_id', true));
ALTER TABLE tasks ENABLE ROW LEVEL SECURITY;
ALTER TABLE tasks FORCE ROW LEVEL SECURITY;
CREATE POLICY tasks_tenant_isolation ON tasks
 USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
        AND owner_subject = current_setting('app.subject_id', true))
 WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
             AND owner_subject = current_setting('app.subject_id', true));
ALTER TABLE audit_outbox ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_outbox FORCE ROW LEVEL SECURITY;
CREATE POLICY audit_tenant_isolation ON audit_outbox
 USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
 WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid);
ALTER TABLE idempotency_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE idempotency_keys FORCE ROW LEVEL SECURITY;
CREATE POLICY idempotency_tenant_isolation ON idempotency_keys
 USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
        AND subject_id = current_setting('app.subject_id', true))
 WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
             AND subject_id = current_setting('app.subject_id', true));
"""

class RlsMigrationAuditTests(unittest.TestCase):
    def make_root(self, sql=MIGRATION):
        temp = tempfile.TemporaryDirectory()
        root = Path(temp.name)
        path = root / "database" / "migrations"
        path.mkdir(parents=True)
        (path / "0001_initial.sql").write_text(sql, encoding="utf-8")
        self.addCleanup(temp.cleanup)
        return root

    def test_all_expected_rls_declarations_are_detected(self):
        result = MODULE.audit(self.make_root())
        self.assertEqual(result["decision"], "REVIEW_REQUIRED")
        self.assertEqual(result["findings"], [])
        self.assertTrue(all(row["rls_forced"] for row in result["tables"].values()))

    def test_missing_force_rls_is_blocked(self):
        sql = MIGRATION.replace("ALTER TABLE tasks FORCE ROW LEVEL SECURITY;", "")
        result = MODULE.audit(self.make_root(sql))
        self.assertEqual(result["decision"], "GAPS_DETECTED")
        self.assertIn("RLS_NOT_FORCED", result["tables"]["tasks"]["findings"])

    def test_missing_subject_scope_is_blocked(self):
        sql = MIGRATION.replace("AND subject_id = current_setting('app.subject_id', true)", "")
        result = MODULE.audit(self.make_root(sql))
        self.assertEqual(result["decision"], "GAPS_DETECTED")
        self.assertIn("USING_MISSING_SUBJECT_ID", result["tables"]["tenant_memberships"]["findings"])


    def test_additional_policy_is_flagged_for_review(self):
        sql = MIGRATION + """
        CREATE POLICY extra_tasks_policy ON tasks
          USING (true) WITH CHECK (true);
        """
        result = MODULE.audit(self.make_root(sql))
        self.assertEqual(result["decision"], "GAPS_DETECTED")
        self.assertIn("MULTIPLE_POLICIES_REQUIRE_REVIEW", result["tables"]["tasks"]["findings"])
\n    def test_missing_role_and_grant_ddl_require_review(self):
        result = MODULE.audit(self.make_root())
        checks = {item["check"] for item in result["findings"]}
        self.assertIn("ROLE_PROVISIONING_NOT_DEFINED_IN_MIGRATION", checks)
        self.assertIn("GRANTS_NOT_DEFINED_IN_MIGRATION", checks)
        self.assertEqual(result["decision"], "REVIEW_REQUIRED")

    def test_missing_migration_requires_review(self):
        with tempfile.TemporaryDirectory() as directory:
            result = MODULE.audit(Path(directory))
        self.assertEqual(result["decision"], "REVIEW_REQUIRED")
        self.assertEqual(len(result["missing_inputs"]), 1)

if __name__ == "__main__":
    unittest.main()
