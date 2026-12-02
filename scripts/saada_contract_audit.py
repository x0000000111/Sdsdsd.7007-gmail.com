#!/usr/bin/env python3
"""Read-only, dependency-free comparison of documented OpenAPI paths and WSGI routes."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

def openapi_paths(text: str) -> set[str]:
    # OpenAPI path keys are top-level children of the paths mapping (two spaces).
    return set(re.findall(r"^  (/[^\s:]+):\s*$", text, flags=re.MULTILINE))

def implemented_routes(text: str) -> set[str]:
    found = set()
    for pattern in (
        r"""path\s*==\s*["']([^"']+)["']""",
        r"""path\s*!=\s*["']([^"']+)["']""",
    ):
        found.update(re.findall(pattern, text))
    return found

def audit(root: Path) -> dict:
    contract_path = root / "contracts/openapi.yaml"
    api_path = root / "src/saada/api.py"
    if not contract_path.is_file() or not api_path.is_file():
        missing = [str(p.relative_to(root)) for p in (contract_path, api_path) if not p.is_file()]
        return {
            "tool": "saada-read-only-contract-audit",
            "decision": "REVIEW_REQUIRED",
            "missing_inputs": missing,
            "external_connections": False,
            "file_mutations": False,
        }

    contract = contract_path.read_text(encoding="utf-8")
    api = api_path.read_text(encoding="utf-8")
    declared = openapi_paths(contract)
    implemented = implemented_routes(api)
    missing_routes = sorted(declared - implemented)
    undocumented_routes = sorted(implemented - declared)

    # Targeted semantic checks expose known contract/API differences without pretending
    # to be a full OpenAPI parser or proof of runtime behavior.
    checks = {
        "health_live_route": "/health/live" in implemented,
        "health_ready_route": "/health/ready" in implemented,
        "task_transition_route": "/v1/tasks/{task_id}/transitions" in implemented,
        "legacy_health_route_present": "/health" in implemented,
        "legacy_tasks_response_envelope_present": '"tasks": tasks' in api,
        "contract_items_envelope_present": "next_cursor" in api and '"items"' in api,
        "contract_idempotency_header_handling_present": "HTTP_IDEMPOTENCY_KEY" in api,
        "contract_membership_resolver_integration_present": "ActiveMembershipResolver" in api,
    }
    gaps = [name for name, passed in checks.items() if not passed]
    return {
        "tool": "saada-read-only-contract-audit",
        "mode": "static_text_comparison",
        "external_connections": False,
        "database_queries": False,
        "file_mutations": False,
        "declared_openapi_paths": sorted(declared),
        "implemented_literal_routes": sorted(implemented),
        "contract_paths_without_detected_route": missing_routes,
        "detected_routes_not_in_contract": undocumented_routes,
        "semantic_checks": checks,
        "gaps": gaps,
        "decision": "GAPS_DETECTED" if missing_routes or gaps else "STATIC_ALIGNMENT_ONLY",
        "limitations": [
            "Not a complete OpenAPI parser.",
            "Literal route detection can miss dynamically composed routes.",
            "Does not execute the WSGI application or prove authentication, authorization, or response schemas.",
            "Static alignment is not production readiness.",
        ],
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    result = audit(args.root.resolve())
    print(json.dumps(result, indent=2, sort_keys=True))
    return 1 if result.get("decision") == "GAPS_DETECTED" or result.get("decision") == "REVIEW_REQUIRED" else 0

if __name__ == "__main__":
    sys.exit(main())
