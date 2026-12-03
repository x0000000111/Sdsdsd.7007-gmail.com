"""Tests for fail-closed cross-report consistency validation."""
import unittest

from saada.report_consistency import validate_reports


def report(agent, findings=None):
    return {"agent": agent, "findings": findings or []}


def finding(agent, code="EXAMPLE", severity="block"):
    return {"agent": agent, "code": code, "severity": severity, "message": "evidence missing"}


ALL_AGENTS = [
    "repository_scout", "security_auditor", "cost_permission_guard",
    "membership_lifecycle_auditor", "privacy_auditor", "recovery_auditor",
    "dependency_auditor", "evidence_provenance_auditor",
]


def clean_reports():
    return [report(agent) for agent in ALL_AGENTS]


def with_replacement(agent_name, replacement):
    return [replacement if item["agent"] == agent_name else item for item in clean_reports()]


class ReportConsistencyTests(unittest.TestCase):
    def test_clean_reports_only_eligible_for_human_review(self):
        result = validate_reports(clean_reports())
        self.assertTrue(result["valid"])
        self.assertEqual(result["decision"], "ELIGIBLE_FOR_HUMAN_REVIEW")
        self.assertFalse(result["deployment_authorized"])

    def test_any_blocker_forces_no_go(self):
        result = validate_reports(with_replacement("security_auditor", report("security_auditor", [finding("security_auditor")])))
        self.assertEqual(result["decision"], "NO_GO")
        self.assertEqual(result["blocker_count"], 1)

    def test_review_finding_forces_no_go(self):
        result = validate_reports(with_replacement("evidence_provenance_auditor", report("evidence_provenance_auditor", [finding("evidence_provenance_auditor", severity="review")])))
        self.assertEqual(result["decision"], "NO_GO")

    def test_duplicate_agent_reports_block(self):
        result = validate_reports([*clean_reports(), report("security_auditor")])
        self.assertFalse(result["valid"])
        self.assertIn("DUPLICATE_AGENT", {item["code"] for item in result["errors"]})
        self.assertEqual(result["decision"], "NO_GO")

    def test_duplicate_finding_codes_block(self):
        result = validate_reports([*clean_reports()[:-1], report("evidence_provenance_auditor", [
            finding("evidence_provenance_auditor", "SAME"), finding("evidence_provenance_auditor", "SAME", "info")
        ])])
        self.assertIn("DUPLICATE_FINDING_CODE", {item["code"] for item in result["errors"]})
        self.assertEqual(result["decision"], "NO_GO")

    def test_finding_cannot_claim_another_agent_identity(self):
        result = validate_reports([*clean_reports()[:-1], report("evidence_provenance_auditor", [finding("privacy_auditor")])])
        self.assertIn("MALFORMED_FINDING_FIELDS", {item["code"] for item in result["errors"]})
        self.assertEqual(result["decision"], "NO_GO")

    def test_unhashable_severity_is_rejected_without_exception(self):
        reports = with_replacement("security_auditor", report("security_auditor", [
            {"agent": "security_auditor", "code": "BAD", "severity": ["block"],
             "message": "malformed severity"}
        ]))
        result = validate_reports(reports)
        self.assertIn("MALFORMED_FINDING_FIELDS", {item["code"] for item in result["errors"]})
        self.assertEqual(result["decision"], "NO_GO")

    def test_unknown_agent_is_rejected(self):
        result = validate_reports([*clean_reports()[:-1], report("release_gate_agent")])
        self.assertIn("UNKNOWN_AGENT", {item["code"] for item in result["errors"]})
        self.assertEqual(result["decision"], "NO_GO")

    def test_missing_specialist_report_blocks(self):
        result = validate_reports(clean_reports()[:-1])
        self.assertIn("MISSING_AGENT_REPORT", {item["code"] for item in result["errors"]})
        self.assertEqual(result["decision"], "NO_GO")

    def test_malformed_report_collection_fails_closed(self):
        result = validate_reports({"agent": "security_auditor"})
        self.assertEqual(result["decision"], "NO_GO")
        self.assertFalse(result["deployment_authorized"])


if __name__ == "__main__":
    unittest.main()
