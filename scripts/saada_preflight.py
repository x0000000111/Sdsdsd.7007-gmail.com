#!/usr/bin/env python3
"""Read-only SAADA repository preflight. Uses Python stdlib; never connects externally."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REQUIRED_FILES = (
    "src/saada/postgres.py",
    "src/saada/postgres_repository.py",
    "src/saada/membership.py",
    "src/saada/policy.py",
    "src/saada/transitions.py",
    "src/saada/analytics.py",
    "database/migrations/0001_initial.sql",
    "tests/test_postgres_transaction.py",
    "tests/test_postgres_repository.py",
    "tests/test_membership.py",
    "tests/test_analytics.py",
    "docs/production-release-gates.md",
    "docs/database-migration-preflight-acceptance-matrix.md",
    "docs/backup-restore-disaster-recovery-plan.md",
    "docs/postgres-test-harness-safety-design.md",
)

TENANT_TABLES = ("tenant_memberships", "tasks", "audit_outbox", "idempotency_keys")
REQUIRED_MIGRATION_TOKENS = (
    "ENABLE ROW LEVEL SECURITY",
    "FORCE ROW LEVEL SECURITY",
    "CREATE POLICY",
)

def check(root: Path) -> dict:
    findings: list[dict[str, str]] = []
    missing = [p for p in REQUIRED_FILES if not (root / p).is_file()]
    for path in missing:
        findings.append({"level": "BLOCK", "check": "required_file", "detail": path})

    migration_path = root / "database/migrations/0001_initial.sql"
    if migration_path.is_file():
        sql = migration_path.read_text(encoding="utf-8").upper()
        for token in REQUIRED_MIGRATION_TOKENS:
            if token not in sql:
                findings.append({"level": "BLOCK", "check": "migration_marker", "detail": token})
        for table in TENANT_TABLES:
            table_sql = re.search(
                rf"ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?{re.escape(table)}\b[\s\S]{{0,300}}?FORCE\s+ROW\s+LEVEL\s+SECURITY",
                sql,
            )
            if not table_sql:
                findings.append({
                    "level": "REVIEW",
                    "check": "table_force_rls",
                    "detail": f"Could not statically confirm FORCE RLS near {table}; inspect migration manually",
                })

    # This tool is intentionally repository-only: it does not read environment variables,
    # import application modules, open sockets, execute SQL, or mutate files.
    result = {
        "tool": "saada-read-only-preflight",
        "mode": "static_repository_inspection",
        "external_connections": False,
        "database_queries": False,
        "file_mutations": False,
        "required_files_checked": len(REQUIRED_FILES),
        "missing_required_files": missing,
        "findings": findings,
        "decision": "REVIEW_REQUIRED" if findings else "STATIC_CHECKS_ONLY",
        "limitations": [
            "Does not execute tests.",
            "Does not prove PostgreSQL RLS, grants, transaction, concurrency, or restore behavior.",
            "Does not establish production readiness.",
        ],
    }
    return result

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    result = check(args.root.resolve())
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if any(item["level"] == "BLOCK" for item in result["findings"]) else 0

if __name__ == "__main__":
    sys.exit(main())
