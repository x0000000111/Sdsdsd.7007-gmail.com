#!/usr/bin/env python3
"""Read-only AST audit of SAADA role and task-transition security matrices."""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path

EXPECTED_ROLES = {"reader", "operator", "security_reviewer", "tenant_admin"}
EXPECTED_SENSITIVE_DENY = {"deploy", "change_iam", "change_billing", "delete_data", "external_write"}
EXPECTED_STATES = {"queued", "running", "blocked", "succeeded", "failed", "cancelled"}
TERMINAL_STATES = {"succeeded", "failed", "cancelled"}

def assignments(path: Path) -> dict:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    values = {}
    for node in tree.body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            value = node.value
            for target in targets:
                if isinstance(target, ast.Name) and value is not None:
                    try:
                        values[target.id] = ast.literal_eval(value)
                    except (ValueError, TypeError):
                        pass
    return values

def audit(root: Path) -> dict:
    policy_path = root / "src/saada/policy.py"
    transitions_path = root / "src/saada/transitions.py"
    membership_path = root / "src/saada/membership.py"
    missing = [str(p.relative_to(root)) for p in (policy_path, transitions_path, membership_path) if not p.is_file()]
    if missing:
        return {"tool": "saada-security-matrix-audit", "decision": "REVIEW_REQUIRED", "missing_inputs": missing}

    policy = assignments(policy_path)
    transition = assignments(transitions_path)
    membership_text = membership_path.read_text(encoding="utf-8")

    role_actions = policy.get("ROLE_ACTIONS", {})
    sensitive = policy.get("SENSITIVE_ACTIONS", set())
    graph = transition.get("_ALLOWED_TRANSITIONS", {})
    states = transition.get("TASK_STATES", set())

    findings = []
    if set(role_actions) != EXPECTED_ROLES:
        findings.append({"level": "BLOCK", "check": "role_inventory", "detail": sorted(role_actions)})
    if not EXPECTED_SENSITIVE_DENY.issubset(set(sensitive)):
        findings.append({"level": "BLOCK", "check": "sensitive_action_inventory", "detail": sorted(set(sensitive))})
    for role, actions in role_actions.items():
        leaked = sorted(set(actions) & EXPECTED_SENSITIVE_DENY)
        if leaked:
            findings.append({"level": "BLOCK", "check": "sensitive_role_grant", "detail": {"role": role, "actions": leaked}})
    if set(states) != EXPECTED_STATES or set(graph) != EXPECTED_STATES:
        findings.append({"level": "BLOCK", "check": "task_state_inventory", "detail": {"states": sorted(states), "graph": sorted(graph)}})
    for state in TERMINAL_STATES:
        if graph.get(state):
            findings.append({"level": "BLOCK", "check": "terminal_state_mutable", "detail": {"state": state, "next": sorted(graph[state])}})
    for state, next_states in graph.items():
        unknown = sorted(set(next_states) - EXPECTED_STATES)
        if unknown:
            findings.append({"level": "BLOCK", "check": "unknown_transition_target", "detail": {"state": state, "targets": unknown}})

    membership_roles = set()
    for role in EXPECTED_ROLES:
        if f'"{role}"' in membership_text or f"'{role}'" in membership_text:
            membership_roles.add(role)
    if membership_roles != EXPECTED_ROLES:
        findings.append({"level": "REVIEW", "check": "membership_policy_role_drift", "detail": sorted(membership_roles)})

    return {
        "tool": "saada-security-matrix-audit",
        "mode": "read_only_ast_and_text_inspection",
        "external_connections": False,
        "database_queries": False,
        "file_mutations": False,
        "roles": sorted(role_actions),
        "sensitive_actions_denied_by_matrix": sorted(sensitive),
        "task_states": sorted(states),
        "terminal_states": sorted(TERMINAL_STATES),
        "membership_roles_detected": sorted(membership_roles),
        "findings": findings,
        "decision": "GAPS_DETECTED" if findings else "STATIC_MATRIX_CONSISTENT",
        "limitations": [
            "Does not execute authorization code or requests.",
            "Does not prove database grants, RLS, membership lookup, or identity token verification.",
            "Text/AST consistency is not a security certification.",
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
