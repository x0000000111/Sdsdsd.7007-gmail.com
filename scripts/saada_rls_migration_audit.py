#!/usr/bin/env python3
"""Read-only static audit of SAADA PostgreSQL RLS migration declarations."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

EXPECTED = {
    "tenant_memberships": ("tenant_memberships_isolation", ("tenant_id", "subject_id")),
    "tasks": ("tasks_tenant_isolation", ("tenant_id", "owner_subject")),
    "audit_outbox": ("audit_tenant_isolation", ("tenant_id",)),
    "idempotency_keys": ("idempotency_tenant_isolation", ("tenant_id", "subject_id")),
}

def audit(root: Path) -> dict:
    path = root / "database" / "migrations" / "0001_initial.sql"
    if not path.is_file():
        return {"tool": "saada-rls-migration-audit", "decision": "REVIEW_REQUIRED",
                "missing_inputs": [str(path.relative_to(root))]}
    sql = path.read_text(encoding="utf-8")
    normalized = re.sub(r"--[^\n]*", "", sql).lower()
    findings = []
    table_results = {}

    for table, (policy, columns) in EXPECTED.items():
        enabled = bool(re.search(rf"alter\s+table\s+(?:if\s+exists\s+)?{table}\s+enable\s+row\s+level\s+security\s*;", normalized))
        forced = bool(re.search(rf"alter\s+table\s+(?:if\s+exists\s+)?{table}\s+force\s+row\s+level\s+security\s*;", normalized))
        policy_matches = list(re.finditer(
            rf"create\s+policy\s+\w+\s+on\s+{table}\b(?P<body>.*?);", normalized, re.S))
        policy_match = next((match for match in policy_matches
                             if re.match(rf"create\s+policy\s+{re.escape(policy)}\s+on\s+{table}\b", match.group(0))), None)
        body = policy_match.group("body") if policy_match else ""
        using = re.search(r"\busing\s*\((.*)\)\s*with\s+check\b", body, re.S)
        check = re.search(r"\bwith\s+check\s*\((.*)\)\s*$", body, re.S)
        using_text = using.group(1) if using else ""
        check_text = check.group(1) if check else ""
        missing = []
        if not enabled: missing.append("RLS_NOT_ENABLED")
        if not forced: missing.append("RLS_NOT_FORCED")
        if not policy_match: missing.append("EXPECTED_POLICY_MISSING")
        if len(policy_matches) > 1: missing.append("MULTIPLE_POLICIES_REQUIRE_REVIEW")
        for column in columns:
            if column not in using_text: missing.append(f"USING_MISSING_{column.upper()}")
            if column not in check_text: missing.append(f"WITH_CHECK_MISSING_{column.upper()}")
        table_results[table] = {
            "rls_enabled": enabled,
            "rls_forced": forced,
            "expected_policy_found": bool(policy_match),
            "policy_count_detected": len(policy_matches),
            "using_columns_detected": [column for column in columns if column in using_text],
            "with_check_columns_detected": [column for column in columns if column in check_text],
            "findings": missing,
        }
        for item in missing:
            findings.append({"level": "BLOCK", "table": table, "check": item})

    if "create extension if not exists pgcrypto" not in normalized:
        findings.append({"level": "REVIEW", "check": "PGCRYPTO_EXTENSION_DECLARATION_MISSING"})
    role_ddl = bool(re.search(r"\bcreate\s+role\b", normalized))
    grant_ddl = bool(re.search(r"\bgrant\b", normalized))
    if not role_ddl:
        findings.append({"level": "REVIEW", "check": "ROLE_PROVISIONING_NOT_DEFINED_IN_MIGRATION"})
    if not grant_ddl:
        findings.append({"level": "REVIEW", "check": "GRANTS_NOT_DEFINED_IN_MIGRATION"})
    if re.search(r"\bsecurity\s+definer\b", normalized):
        findings.append({"level": "REVIEW", "check": "SECURITY_DEFINER_PRESENT_REQUIRES_SEPARATE_REVIEW"})
    if re.search(r"\b(bypassrls|superuser)\b", normalized):
        findings.append({"level": "BLOCK", "check": "PRIVILEGED_ROLE_ATTRIBUTE_MENTIONED"})

    blocking = any(item["level"] == "BLOCK" for item in findings)
    return {
        "tool": "saada-rls-migration-audit",
        "mode": "read_only_static_sql_text_inspection",
        "migration": str(path.relative_to(root)),
        "external_connections": False,
        "database_queries": False,
        "file_mutations": False,
        "tables": table_results,
        "role_ddl_detected": role_ddl,
        "grant_ddl_detected": grant_ddl,
        "findings": findings,
        "decision": "GAPS_DETECTED" if blocking else ("REVIEW_REQUIRED" if findings else "STATIC_DECLARATIONS_PRESENT"),
        "limitations": [
            "This is a narrow text-pattern audit, not a PostgreSQL SQL parser.",
            "It does not prove policy semantics, effective grants, table ownership, or runtime RLS behavior.",
            "Additional permissive policies require PostgreSQL catalog inspection; this text check only flags detected declarations.",
            "Provider/version compatibility and membership bootstrap require separate evidence and review.",
        ],
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    result = audit(args.root.resolve())
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if result["decision"] in {"GAPS_DETECTED", "REVIEW_REQUIRED"} else 0

if __name__ == "__main__":
    sys.exit(main())
