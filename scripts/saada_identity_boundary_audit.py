#!/usr/bin/env python3
"""Read-only static audit of SAADA's API identity and membership boundary."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

def audit(root: Path) -> dict:
    api_path = root / "src/saada/api.py"
    membership_path = root / "src/saada/membership.py"
    missing = [str(p.relative_to(root)) for p in (api_path, membership_path) if not p.is_file()]
    if missing:
        return {"tool": "saada-identity-boundary-audit", "decision": "REVIEW_REQUIRED", "missing_inputs": missing}

    api = api_path.read_text(encoding="utf-8")
    membership = membership_path.read_text(encoding="utf-8")

    checks = {
        "injectable_identity_verifier": "_identity_verifier" in api and ".verify(token)" in api,
        "issuer_checked": 'claims.get("iss")' in api,
        "audience_checked": 'claims.get("aud")' in api,
        "subject_checked": 'claims.get("sub")' in api,
        "membership_resolver_integrated_into_api": "ActiveMembershipResolver" in api,
        "membership_lookup_uses_verified_subject": "lookup_active(subject)" in membership or "self._lookup_active(subject)" in membership,
        "ambiguous_membership_denied": "active_membership_not_unambiguous" in membership,
        "request_body_role_rejected": '"role" in payload' in api or "'role' in payload" in api,
    }

    findings = []
    for name, passed in checks.items():
        if not passed:
            findings.append({
                "level": "BLOCK" if name in {
                    "injectable_identity_verifier",
                    "issuer_checked",
                    "audience_checked",
                    "subject_checked",
                    "membership_resolver_integrated_into_api",
                    "membership_lookup_uses_verified_subject",
                    "ambiguous_membership_denied",
                } else "REVIEW",
                "check": name,
                "detail": "Required identity-boundary evidence not detected in source",
            })

    # Legacy token-embedded role authorization is surfaced for review because the
    # release contract requires an authoritative active-membership lookup.
    if re.search(r'role\s*=\s*claims\.get\(["\']saada_role["\']\)', api):
        findings.append({
            "level": "BLOCK",
            "check": "legacy_token_role_authorization",
            "detail": "API derives authorization role from a token claim instead of the authoritative membership resolver",
        })

    return {
        "tool": "saada-identity-boundary-audit",
        "mode": "read_only_source_inspection",
        "external_connections": False,
        "database_queries": False,
        "file_mutations": False,
        "checks": checks,
        "findings": findings,
        "decision": "GAPS_DETECTED" if findings else "STATIC_IDENTITY_CHECKS_ONLY",
        "limitations": [
            "Does not verify JWT signatures, key rotation, expiry, revocation, or provider configuration.",
            "Does not execute API requests or membership queries.",
            "A detected integration pattern is not proof of correct runtime authorization.",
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
