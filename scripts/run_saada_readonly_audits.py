#!/usr/bin/env python3
"""Run SAADA's read-only local audits and emit one consolidated JSON report."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

AUDITS = (
    "scripts/saada_preflight.py",
    "scripts/saada_contract_audit.py",
    "scripts/saada_security_matrix_audit.py",
    "scripts/saada_identity_boundary_audit.py",
    "scripts/saada_rls_migration_audit.py",
)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve()
    results = []
    for relative_script in AUDITS:
        script = root / relative_script
        if not script.is_file():
            results.append({
                "script": relative_script,
                "exit_code": 127,
                "stdout": "",
                "stderr": "audit_script_missing",
            })
            continue
        try:
            completed = subprocess.run(
                [sys.executable, str(script), "--root", str(root)],
                cwd=str(root),
                text=True,
                capture_output=True,
                check=False,
                timeout=30,
            )
            try:
                payload = json.loads(completed.stdout)
            except json.JSONDecodeError:
                payload = None
            results.append({
                "script": relative_script,
                "exit_code": completed.returncode,
                "result": payload,
                "stderr": completed.stderr[-2000:],
            })
        except subprocess.TimeoutExpired:
            results.append({
                "script": relative_script,
                "exit_code": 124,
                "result": None,
                "stderr": "audit_timeout_after_30_seconds",
            })
        except OSError as exc:
            results.append({
                "script": relative_script,
                "exit_code": 126,
                "result": None,
                "stderr": str(exc)[:2000],
            })

    report = {
        "tool": "saada-read-only-audit-suite",
        "mode": "local_repository_static_checks",
        "external_connections": False,
        "database_queries": False,
        "file_mutations": False,
        "audits": results,
        "decision": "GAPS_DETECTED" if any(item["exit_code"] != 0 for item in results) else "STATIC_CHECKS_ONLY",
        "limitations": [
            "Runs static source/document checks only; no unit or integration tests.",
            "Does not contact GitHub, cloud, databases, identity providers, or external services.",
            "Does not prove runtime behavior or production readiness.",
        ],
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    return 1 if report["decision"] == "GAPS_DETECTED" else 0

if __name__ == "__main__":
    sys.exit(main())
