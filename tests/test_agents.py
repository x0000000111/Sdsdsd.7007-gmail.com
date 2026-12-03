"""Tests for the deterministic SAADA multi-agent supervisor."""
import unittest

from saada.agents import SAADAMultiAgentSupervisor


class MultiAgentSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.supervisor = SAADAMultiAgentSupervisor()

    def test_default_evidence_fails_closed(self):
        result = self.supervisor.review({})
        self.assertEqual(result["release_gate"]["decision"], "NO_GO")
        self.assertFalse(result["release_gate"]["deployment_authorized"])
        self.assertTrue(result["release_gate"]["human_approval_required"])

    def test_complete_evidence_is_only_eligible_for_human_review(self):
        controls = [
            "identity_verification_tested", "membership_resolution_integrated",
            "rls_runtime_tested_as_non_owner", "cross_tenant_denial_tested",
            "audit_atomicity_tested", "membership_self_promotion_denied",
            "client_role_input_rejected", "membership_revocation_freshness_tested",
            "membership_changes_audited", "membership_admin_separated",
            "telemetry_redaction_tested", "no_sensitive_ids_in_metrics",
            "retention_policy_reviewed", "secret_scan_evidence",
            "isolated_postgres_restore_drill_passed", "restore_integrity_checks_passed",
            "rpo_rto_measured", "rollback_rehearsal_passed", "dependencies_pinned",
            "dependency_vulnerability_reviewed", "build_provenance_verified",
            "licenses_reviewed",
        ]
        evidence = {
            "files_present": [
                "contracts/openapi.yaml",
                "database/migrations/0001_initial.sql",
                "src/saada/api.py",
                "src/saada/membership.py",
                "src/saada/postgres_repository.py",
            ],
            "proposed_actions": [{"class": "local_static"}],
            "evidence_records": [{
                "control": control,
                "status": "passed",
                "artifact_sha256": "a" * 64,
                "source": "test-artifact",
                "verifier": "independent-review",
            } for control in controls],
        }
        evidence.update({control: True for control in controls})
        result = self.supervisor.review(evidence)
        self.assertEqual(result["release_gate"]["decision"], "ELIGIBLE_FOR_HUMAN_REVIEW")
        self.assertFalse(result["release_gate"]["deployment_authorized"])

    def test_external_or_billable_action_is_blocked(self):
        result = self.supervisor.review({
            "proposed_actions": [
                {"class": "cloud_provisioning"},
                {"class": "hosted_ci"},
                {"class": "external_write"},
            ]
        })
        guard = result["reports"][2]
        self.assertEqual(len(guard["findings"]), 3)
        self.assertEqual(result["release_gate"]["decision"], "NO_GO")

    def test_unknown_action_class_is_blocked(self):
        result = self.supervisor.review({"proposed_actions": [{"class": "magic_autonomy"}]})
        self.assertEqual(result["reports"][2]["findings"][0]["code"], "UNKNOWN_ACTION_CLASS")
        self.assertEqual(result["release_gate"]["decision"], "NO_GO")

    def test_malformed_action_is_blocked(self):
        result = self.supervisor.review({"proposed_actions": ["deploy"]})
        self.assertEqual(result["reports"][2]["findings"][0]["code"], "MALFORMED_ACTION")

    def test_malformed_file_inventory_is_blocked(self):
        result = self.supervisor.review({"files_present": [{"path": "fake"}]})
        scout = next(item for item in result["reports"] if item["agent"] == "repository_scout")
        self.assertEqual(scout["findings"][0]["code"], "MALFORMED_FILE_INVENTORY")
        self.assertEqual(result["release_gate"]["decision"], "NO_GO")

    def test_non_mapping_evidence_is_rejected(self):
        with self.assertRaises(TypeError):
            self.supervisor.review([])

    def test_non_list_action_collection_is_blocked(self):
        result = self.supervisor.review({"proposed_actions": {"class": "read_only"}})
        guard = next(item for item in result["reports"] if item["agent"] == "cost_permission_guard")
        self.assertEqual(guard["findings"][0]["code"], "MALFORMED_ACTION_LIST")
        self.assertEqual(result["release_gate"]["decision"], "NO_GO")

    def test_non_string_action_class_is_blocked(self):
        result = self.supervisor.review({"proposed_actions": [{"class": ["read_only"]}]})
        guard = next(item for item in result["reports"] if item["agent"] == "cost_permission_guard")
        self.assertEqual(guard["findings"][0]["code"], "UNKNOWN_ACTION_CLASS")

    def test_missing_evidence_provenance_blocks_release(self):
        result = self.supervisor.review({})
        provenance = next(
            item for item in result["reports"]
            if item["agent"] == "evidence_provenance_auditor"
        )
        self.assertEqual(len(provenance["findings"]), 22)
        self.assertEqual(result["release_gate"]["decision"], "NO_GO")

    def test_malformed_evidence_provenance_is_blocked(self):
        result = self.supervisor.review({"evidence_records": ["not-a-record"]})
        provenance = next(
            item for item in result["reports"]
            if item["agent"] == "evidence_provenance_auditor"
        )
        self.assertTrue(any(
            item["code"] == "MALFORMED_EVIDENCE_RECORD"
            for item in provenance["findings"]
        ))

    def test_invalid_digest_does_not_count_as_provenance(self):
        result = self.supervisor.review({
            "evidence_records": [{
                "control": "identity_verification_tested",
                "status": "passed",
                "artifact_sha256": "not-a-digest",
                "source": "test-run",
                "verifier": "reviewer",
            }]
        })
        provenance = next(
            item for item in result["reports"]
            if item["agent"] == "evidence_provenance_auditor"
        )
        self.assertTrue(any(
            item["code"] == "EVIDENCE_PROVENANCE_IDENTITY_VERIFICATION_TESTED"
            for item in provenance["findings"]
        ))

    def test_duplicate_conflicting_evidence_records_block(self):
        result = self.supervisor.review({
            "identity_verification_tested": True,
            "evidence_records": [
                {
                    "control": "identity_verification_tested",
                    "status": "passed",
                    "artifact_sha256": "a" * 64,
                    "source": "test-run-a",
                    "verifier": "reviewer-a",
                },
                {
                    "control": "identity_verification_tested",
                    "status": "failed",
                    "artifact_sha256": "b" * 64,
                    "source": "test-run-b",
                    "verifier": "reviewer-b",
                },
            ],
        })
        provenance = next(
            item for item in result["reports"]
            if item["agent"] == "evidence_provenance_auditor"
        )
        codes = {item["code"] for item in provenance["findings"]}
        self.assertIn("DUPLICATE_EVIDENCE_IDENTITY_VERIFICATION_TESTED", codes)
        self.assertEqual(result["release_gate"]["decision"], "NO_GO")

    def test_provenance_record_without_positive_control_flag_blocks(self):
        result = self.supervisor.review({
            "evidence_records": [{
                "control": "identity_verification_tested",
                "status": "passed",
                "artifact_sha256": "a" * 64,
                "source": "test-run",
                "verifier": "reviewer",
            }]
        })
        provenance = next(
            item for item in result["reports"]
            if item["agent"] == "evidence_provenance_auditor"
        )
        self.assertTrue(any(
            item["code"] == "EVIDENCE_PROVENANCE_IDENTITY_VERIFICATION_TESTED"
            for item in provenance["findings"]
        ))

    def test_specialist_agents_and_backlog_are_present(self):
        result = self.supervisor.review({})
        names = {item["agent"] for item in result["reports"]}
        self.assertTrue({
            "membership_lifecycle_auditor",
            "privacy_auditor",
            "recovery_auditor",
            "dependency_auditor",
        }.issubset(names))
        self.assertTrue(result["improvement_backlog"])
        self.assertTrue(result["report_consistency"]["valid"])
        self.assertEqual(result["report_consistency"]["decision"], "NO_GO")
        self.assertTrue(all(
            item["execution"] == "not_executed_requires_review"
            for item in result["improvement_backlog"]
        ))


if __name__ == "__main__":
    unittest.main()
