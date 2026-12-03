#!/usr/bin/env python3
"""Run SAADA's deterministic evidence review from JSON on stdin.

No files, network, subprocesses, credentials, or external services are accessed.
"""
import json
import sys

from saada.agents import SAADAMultiAgentSupervisor


def main() -> int:
    try:
        evidence = json.load(sys.stdin)
        if not isinstance(evidence, dict):
            raise ValueError("input_must_be_json_object")
        report = SAADAMultiAgentSupervisor().review(evidence)
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        print(json.dumps({
            "error": "invalid_input",
            "detail": str(exc),
            "deployment_authorized": False,
        }, sort_keys=True))
        return 2

    print(json.dumps(report, sort_keys=True))
    return 0 if report["release_gate"]["decision"] == "ELIGIBLE_FOR_HUMAN_REVIEW" else 1


if __name__ == "__main__":
    raise SystemExit(main())
