"""Fail-closed validation for serialized specialist reports.

This module accepts data, not executable agents. It never changes or waives findings.
"""
from __future__ import annotations

from typing import Any

ALLOWED_AGENTS = {
    "repository_scout",
    "security_auditor",
    "cost_permission_guard",
    "membership_lifecycle_auditor",
    "privacy_auditor",
    "recovery_auditor",
    "dependency_auditor",
    "evidence_provenance_auditor",
}
ALLOWED_SEVERITIES = {"block", "review", "info"}


def validate_reports(reports: Any) -> dict[str, Any]:
    """Validate report structure and derive a conservative decision.

    Duplicate agents, duplicate finding codes, malformed fields, and unknown
    identities are blockers. Any blocker or review finding yields NO_GO.
    """
    errors: list[dict[str, str]] = []
    normalized: list[dict[str, Any]] = []
    if not isinstance(reports, list):
        return {
            "valid": False,
            "decision": "NO_GO",
            "errors": [{"code": "MALFORMED_REPORT_COLLECTION",
                        "message": "Reports must be a list."}],
            "finding_count": 0,
            "blocker_count": 1,
            "review_count": 0,
            "deployment_authorized": False,
        }

    seen_agents: set[str] = set()
    total_findings = 0
    blockers = 0
    reviews = 0
    for index, report in enumerate(reports):
        if not isinstance(report, dict):
            errors.append({"code": "MALFORMED_REPORT", "message": f"Report {index} is not a mapping."})
            continue
        agent = report.get("agent")
        if not isinstance(agent, str) or agent not in ALLOWED_AGENTS:
            errors.append({"code": "UNKNOWN_AGENT", "message": f"Report {index} has an unknown agent identity."})
            continue
        if agent in seen_agents:
            errors.append({"code": "DUPLICATE_AGENT", "message": f"Duplicate report for agent {agent}."})
            continue
        seen_agents.add(agent)
        findings = report.get("findings")
        if not isinstance(findings, list):
            errors.append({"code": "MALFORMED_FINDINGS", "message": f"Findings for {agent} must be a list."})
            continue
        seen_codes: set[str] = set()
        accepted: list[dict[str, str]] = []
        for finding_index, finding in enumerate(findings):
            if not isinstance(finding, dict):
                errors.append({"code": "MALFORMED_FINDING",
                               "message": f"Finding {finding_index} for {agent} is not a mapping."})
                continue
            code = finding.get("code")
            severity = finding.get("severity")
            owner = finding.get("agent")
            message = finding.get("message")
            if (not isinstance(code, str) or not code.strip()
                    or not isinstance(severity, str)
                    or severity not in ALLOWED_SEVERITIES
                    or owner != agent
                    or not isinstance(message, str) or not message.strip()):
                errors.append({"code": "MALFORMED_FINDING_FIELDS",
                               "message": f"Finding {finding_index} for {agent} has invalid fields."})
                continue
            if code in seen_codes:
                errors.append({"code": "DUPLICATE_FINDING_CODE",
                               "message": f"Duplicate finding code {code} for {agent}."})
                continue
            seen_codes.add(code)
            accepted.append({"agent": agent, "code": code,
                             "severity": severity, "message": message})
            total_findings += 1
            if severity == "block":
                blockers += 1
            elif severity == "review":
                reviews += 1
        normalized.append({"agent": agent, "findings": accepted})

    missing_agents = sorted(ALLOWED_AGENTS - seen_agents)
    for missing_agent in missing_agents:
        errors.append({"code": "MISSING_AGENT_REPORT",
                       "message": f"Required specialist report is missing: {missing_agent}."})
    blockers += len(errors)
    decision = "NO_GO" if blockers or reviews else "ELIGIBLE_FOR_HUMAN_REVIEW"
    return {
        "valid": not errors,
        "decision": decision,
        "errors": errors,
        "normalized_reports": normalized,
        "finding_count": total_findings,
        "blocker_count": blockers,
        "review_count": reviews,
        "deployment_authorized": False,
    }
