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
        present = set(evidence.get("files_present", ()))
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
        for action in requested:
            if not isinstance(action, dict):
                findings.append(Finding(
                    "cost_permission_guard", "MALFORMED_ACTION", "block",
                    "Action descriptor must be a mapping; rejected fail-closed.",
                ))
                continue
            kind = action.get("class")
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
        )
        self._release_gate = ReleaseGateAgent()

    def review(self, evidence: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(evidence, dict):
            raise TypeError("evidence_must_be_mapping")
        reports = [agent.run(evidence) for agent in self._agents]
        decision = self._release_gate.run(reports)
        return {
            "system": "saada_multi_agent_supervisor",
            "mode": "deterministic_local_evidence_review",
            "network_access": False,
            "external_mutations": False,
            "background_execution": False,
            "reports": [report.as_dict() for report in reports],
            "release_gate": decision,
        }
