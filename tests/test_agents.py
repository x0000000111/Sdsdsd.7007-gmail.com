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

    def test_all_positive_evidence_is_only_eligible_for_human_review(self):
        evidence = {
            "files_present": [
                "contracts/openapi.yaml",
                "database/migrations/0001_initial.sql",
                "src/saada/api.py",
                "src/saada/membership.py",
                "src/saada/postgres_repository.py",
            ],
            "identity_verification_tested": True,
            "membership_resolution_integrated": True,
            "rls_runtime_tested_as_non_owner": True,
            "cross_tenant_denial_tested": True,
            "audit_atomicity_tested": True,
            "proposed_actions": [{"class": "local_static"}],
        }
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

    def test_non_mapping_evidence_is_rejected(self):
        with self.assertRaises(TypeError):
            self.supervisor.review([])


if __name__ == "__main__":
    unittest.main()
