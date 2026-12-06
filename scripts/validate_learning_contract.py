"""Offline standards-based contract validation plus dual-engine policy checks."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any
import sys

ROOT = Path(__file__).resolve().parents[1]
# Direct script execution sets sys.path[0] to scripts/, not the repository root.
# Add the root explicitly so both CLI and pytest module imports resolve identically.
sys.path.insert(0, str(ROOT))

from jsonschema import Draft202012Validator, FormatChecker

from scripts.dual_validation import run_dual_validation

SCHEMA_PATH = ROOT / "schemas" / "learning-audit-event.schema.json"


def validate_events(events: list[Any]) -> dict[str, Any]:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    seen: set[str] = set()
    results = []

    for index, event in enumerate(events):
        schema_errors = sorted(
            error.message for error in validator.iter_errors(event)
        )
        duplicate = False
        if isinstance(event, dict):
            event_id = event.get("event_id")
            if isinstance(event_id, str):
                duplicate = event_id in seen
                seen.add(event_id)
        dual = run_dual_validation(event)
        violations = list(schema_errors)
        if duplicate:
            violations.append("duplicate_event_id")
        if dual["decision"] != "accepted":
            violations.append("dual_engine_rejected")
        accepted = not violations
        results.append({
            "index": index,
            "event_id": event.get("event_id") if isinstance(event, dict) else None,
            "decision": "accepted" if accepted else "quarantined",
            "schema_valid": not schema_errors,
            "schema_errors": schema_errors,
            "duplicate_event_id": duplicate,
            "dual_validation": dual,
            "violations": violations,
        })

    accepted_count = sum(item["decision"] == "accepted" for item in results)
    return {
        "pipeline": "offline-contract-and-dual-engine",
        "events_in": len(events),
        "accepted": accepted_count,
        "quarantined": len(events) - accepted_count,
        "external_calls": 0,
        "external_transfers": 0,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input", nargs="?",
        default=str(ROOT / "tests" / "fixtures" / "synthetic-learning-event.json"),
    )
    args = parser.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    events = payload if isinstance(payload, list) else [payload]
    result = validate_events(events)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["quarantined"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
