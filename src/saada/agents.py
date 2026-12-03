"""Deterministic, local-only multi-agent supervisor for SAADA.

Agents inspect caller-supplied evidence dictionaries. They do not access the
network, execute repository code, invoke tools, or mutate external systems.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Iterable


@dataclass(frozen=True)
class Finding:
    agent: str
    code: str
    severity: str
    message: str


@dataclass(frozen=True)
class AgentReport:
    agent: str
    findings: tuple[Finding, ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "agent": self.agent,
            "findings": [asdict(item) for item in self.findings],
        }


class RepositoryScout:
    """Checks only a supplied inventory of repository paths."""

    REQUIRED = (
        "contracts/openapi.yaml",
        "database/migrations/0001_initial.sql",
        "src/saada/api.py",
        "src/saada/membership.py",
        "src/saada/postgres_repository.py",
    )

    def run(self, evidence: dict[str, Any]) -> AgentReport:
        supplied = evidence.get("files_present", ())
        if not isinstance(supplied, (list, tuple)) or any(
            not isinstance(path, str) for path in supplied
        ):
            return AgentReport("repository_scout", (
                Finding("repository_scout", "MALFORMED_FILE_INVENTORY", "block",
                        "File inventory must be a list or tuple of string paths."),
            ))
        present = set(supplied)
        missing = [path for path in self.REQUIRED if path not in present]
        findings = tuple(
            Finding("repository_scout", "REQUIRED_FILE_MISSING", "review",
                    f"Required path not confirmed in supplied inventory: {path}")
            for path in missing
        )
        return AgentReport("repository_scout", findings)


class SecurityAuditor:
    """Requires explicit positive evidence for security-critical gates."""

    REQUIRED = {
        "identity_verification_tested": "Identity verification is not proven by supplied evidence.",
        "membership_resolution_integrated": "Authoritative membership resolution is not integrated.",
        "rls_runtime_tested_as_non_owner": "RLS has not been tested with a non-owner runtime role.",
        "cross_tenant_denial_tested": "Cross-tenant denial has not been demonstrated.",
        "audit_atomicity_tested": "Transactional audit atomicity has not been demonstrated.",
    }

    def run(self, evidence: dict[str, Any]) -> AgentReport:
        findings = tuple(
            Finding("security_auditor", f"SECURITY_GATE_{key.upper()}", "block", message)
            for key, message in self.REQUIRED.items()
            if evidence.get(key) is not True
        )
        return AgentReport("security_auditor", findings)


class CostAndPermissionGuard:
    """Blocks actions that may cost money or change external state."""

    BLOCKED_CLASSES = {
        "external_write", "deployment", "cloud_provisioning", "iam_change",
        "billing_change", "database_write", "migration_execution",
        "hosted_ci", "scheduled_runner", "third_party_notification",
    }

    def run(self, evidence: dict[str, Any]) -> AgentReport:
        requested = evidence.get("proposed_actions", ())
        findings = []
        if not isinstance(requested, (list, tuple)):
            return AgentReport("cost_permission_guard", (
                Finding("cost_permission_guard", "MALFORMED_ACTION_LIST", "block",
                        "Proposed actions must be a list or tuple; rejected fail-closed."),
            ))
        for action in requested:
            if not isinstance(action, dict):
                findings.append(Finding(
                    "cost_permission_guard", "MALFORMED_ACTION", "block",
                    "Action descriptor must be a mapping; rejected fail-closed.",
                ))
                continue
            kind = action.get("class")
            if not isinstance(kind, str):
                findings.append(Finding(
                    "cost_permission_guard", "UNKNOWN_ACTION_CLASS", "block",
                    "Action class must be a string; rejected fail-closed.",
                ))
                continue
            if kind in self.BLOCKED_CLASSES:
                findings.append(Finding(
                    "cost_permission_guard", "ACTION_REQUIRES_SPECIFIC_APPROVAL", "block",
                    f"Rejected action class pending separate specific approval: {kind}",
                ))
            elif kind not in {"read_only", "local_static", "local_unit_test"}:
                findings.append(Finding(
                    "cost_permission_guard", "UNKNOWN_ACTION_CLASS", "block",
                    f"Unknown action class rejected fail-closed: {kind!r}",
                ))
        return AgentReport("cost_permission_guard", tuple(findings))



class MembershipLifecycleAuditor:
    """Checks evidence for safe membership lifecycle boundaries."""
    REQUIRED = {
        "membership_self_promotion_denied": "Self-promotion denial is not evidenced.",
        "client_role_input_rejected": "Client-supplied roles are not proven rejected.",
        "membership_revocation_freshness_tested": "Revocation/session freshness is not tested.",
        "membership_changes_audited": "Membership change audit trail is not evidenced.",
        "membership_admin_separated": "Membership administration is not separated from runtime API authority.",
    }

    def run(self, evidence: dict[str, Any]) -> AgentReport:
        findings = tuple(
            Finding("membership_lifecycle_auditor", f"MEMBERSHIP_GATE_{key.upper()}", "block", message)
            for key, message in self.REQUIRED.items()
            if evidence.get(key) is not True
        )
        return AgentReport("membership_lifecycle_auditor", findings)


class PrivacyAuditor:
    """Checks evidence for minimization and safe telemetry."""
    REQUIRED = {
        "telemetry_redaction_tested": "Telemetry redaction is not proven.",
        "no_sensitive_ids_in_metrics": "Metrics cardinality/privacy constraints are not evidenced.",
        "retention_policy_reviewed": "Data retention and deletion policy is not reviewed.",
        "secret_scan_evidence": "Secret scanning evidence is missing.",
    }

    def run(self, evidence: dict[str, Any]) -> AgentReport:
        findings = tuple(
            Finding("privacy_auditor", f"PRIVACY_GATE_{key.upper()}", "block", message)
            for key, message in self.REQUIRED.items()
            if evidence.get(key) is not True
        )
        return AgentReport("privacy_auditor", findings)


class RecoveryAuditor:
    """Requires measured, isolated recovery evidence rather than plan documents."""
    REQUIRED = {
        "isolated_postgres_restore_drill_passed": "Isolated PostgreSQL restore drill is not evidenced.",
        "restore_integrity_checks_passed": "Post-restore integrity checks are not evidenced.",
        "rpo_rto_measured": "RPO/RTO have not been measured.",
        "rollback_rehearsal_passed": "Rollback rehearsal is not evidenced.",
    }

    def run(self, evidence: dict[str, Any]) -> AgentReport:
        findings = tuple(
            Finding("recovery_auditor", f"RECOVERY_GATE_{key.upper()}", "block", message)
            for key, message in self.REQUIRED.items()
            if evidence.get(key) is not True
        )
        return AgentReport("recovery_auditor", findings)


class DependencyAuditor:
    """Checks supplied software-supply-chain evidence; performs no network scan."""
    REQUIRED = {
        "dependencies_pinned": "Dependency pinning is not evidenced.",
        "dependency_vulnerability_reviewed": "Dependency vulnerability review is missing.",
        "build_provenance_verified": "Build provenance is not verified.",
        "licenses_reviewed": "Dependency license review is missing.",
    }

    def run(self, evidence: dict[str, Any]) -> AgentReport:
        findings = tuple(
            Finding("dependency_auditor", f"SUPPLY_CHAIN_GATE_{key.upper()}", "block", message)
            for key, message in self.REQUIRED.items()
            if evidence.get(key) is not True
        )
        return AgentReport("dependency_auditor", findings)



class EvidenceProvenanceAuditor:
    """Checks traceability metadata for security claims; does not verify signatures."""

    REQUIRED_CONTROLS = (
        "identity_verification_tested",
        "membership_resolution_integrated",
        "rls_runtime_tested_as_non_owner",
        "cross_tenant_denial_tested",
        "audit_atomicity_tested",
        "membership_self_promotion_denied",
        "client_role_input_rejected",
        "membership_revocation_freshness_tested",
        "membership_changes_audited",
        "membership_admin_separated",
        "telemetry_redaction_tested",
        "no_sensitive_ids_in_metrics",
        "retention_policy_reviewed",
        "secret_scan_evidence",
        "isolated_postgres_restore_drill_passed",
        "restore_integrity_checks_passed",
        "rpo_rto_measured",
        "rollback_rehearsal_passed",
        "dependencies_pinned",
        "dependency_vulnerability_reviewed",
        "build_provenance_verified",
        "licenses_reviewed",
    )

    def run(self, evidence: dict[str, Any]) -> AgentReport:
        records = evidence.get("evidence_records", ())
        if not isinstance(records, (list, tuple)):
            return AgentReport("evidence_provenance_auditor", (
                Finding("evidence_provenance_auditor", "MALFORMED_EVIDENCE_RECORDS",
                        "block", "Evidence records must be a list or tuple."),
            ))
        by_control: dict[str, list[dict[str, Any]]] = {}
        findings = []
        for record in records:
            if not isinstance(record, dict):
                findings.append(Finding(
                    "evidence_provenance_auditor", "MALFORMED_EVIDENCE_RECORD",
                    "block", "Evidence record must be a mapping.",
                ))
                continue
            control = record.get("control")
            if not isinstance(control, str) or control not in self.REQUIRED_CONTROLS:
                findings.append(Finding(
                    "evidence_provenance_auditor", "UNKNOWN_EVIDENCE_CONTROL",
                    "block", "Evidence record has an unknown or malformed control.",
                ))
                continue
            by_control.setdefault(control, []).append(record)

        for control in self.REQUIRED_CONTROLS:
            matches = by_control.get(control, [])
            valid = len(matches) == 1 and evidence.get(control) is True
            if len(matches) > 1:
                findings.append(Finding(
                    "evidence_provenance_auditor",
                    f"DUPLICATE_EVIDENCE_{control.upper()}",
                    "block",
                    f"Multiple evidence records exist for control: {control}",
                ))
                valid = False
            if len(matches) == 1:
                record = matches[0]
                digest = record.get("artifact_sha256")
                source = record.get("source")
                verifier = record.get("verifier")
                status = record.get("status")
                valid = valid and (
                    status == "passed"
                    and isinstance(digest, str)
                    and len(digest) == 64
                    and all(ch in "0123456789abcdefABCDEF" for ch in digest)
                    and isinstance(source, str) and bool(source.strip())
                    and isinstance(verifier, str) and bool(verifier.strip())
                )
            if not valid:
                findings.append(Finding(
                    "evidence_provenance_auditor",
                    f"EVIDENCE_PROVENANCE_{control.upper()}",
                    "block",
                    f"Evidence is missing, contradictory, unasserted, or malformed for control: {control}",
                ))
        return AgentReport("evidence_provenance_auditor", tuple(findings))


class ImprovementPlanner:
    """Creates a prioritized human-reviewed backlog and never executes it."""
    PRIORITY = {"block": 0, "review": 1, "info": 2}

    def plan(self, reports: Iterable[AgentReport]) -> list[dict[str, str]]:
        items = []
        for report in reports:
            for finding in report.findings:
                items.append({
                    "priority": finding.severity,
                    "agent": finding.agent,
                    "code": finding.code,
                    "task": finding.message,
                    "execution": "not_executed_requires_review",
                })
        return sorted(items, key=lambda item: (
            self.PRIORITY.get(item["priority"], 3), item["agent"], item["code"]
        ))


class ReleaseGateAgent:
    """Produces a conservative release decision from specialist findings."""

    def run(self, reports: Iterable[AgentReport]) -> dict[str, Any]:
        findings = [finding for report in reports for finding in report.findings]
        blocked = any(item.severity == "block" for item in findings)
        review = any(item.severity == "review" for item in findings)
        decision = "NO_GO" if blocked or review else "ELIGIBLE_FOR_HUMAN_REVIEW"
        return {
            "decision": decision,
            "finding_count": len(findings),
            "blocker_count": sum(item.severity == "block" for item in findings),
            "review_count": sum(item.severity == "review" for item in findings),
            "human_approval_required": True,
            "deployment_authorized": False,
        }


class SAADAMultiAgentSupervisor:
    """Runs deterministic specialists and returns a machine-readable report."""

    def __init__(self) -> None:
        self._agents = (
            RepositoryScout(),
            SecurityAuditor(),
            CostAndPermissionGuard(),
            MembershipLifecycleAuditor(),
            PrivacyAuditor(),
            RecoveryAuditor(),
            DependencyAuditor(),
            EvidenceProvenanceAuditor(),
        )
        self._release_gate = ReleaseGateAgent()
        self._planner = ImprovementPlanner()

    def review(self, evidence: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(evidence, dict):
            raise TypeError("evidence_must_be_mapping")
        reports = [agent.run(evidence) for agent in self._agents]
        serialized_reports = [report.as_dict() for report in reports]
        from .report_consistency import validate_reports
        consistency = validate_reports(serialized_reports)
        decision = self._release_gate.run(reports)
        if consistency["decision"] == "NO_GO":
            decision = {
                **decision,
                "decision": "NO_GO",
                "blocker_count": decision["blocker_count"] + consistency["blocker_count"],
            }
        return {
            "system": "saada_multi_agent_supervisor",
            "mode": "deterministic_local_evidence_review",
            "network_access": False,
            "external_mutations": False,
            "background_execution": False,
            "reports": serialized_reports,
            "report_consistency": consistency,
            "improvement_backlog": self._planner.plan(reports),
            "release_gate": decision,
        }
