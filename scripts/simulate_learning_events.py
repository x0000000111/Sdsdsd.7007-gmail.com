"""Offline, deterministic simulator for SAADA SSI synthetic learning events.

Reads JSON events from a file and emits a summary to stdout. It performs no
network access, cloud calls, file writes, or external data transfer.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


ALLOWED_EVENT_TYPES = {
    "ingestion.accepted", "ingestion.quarantined", "validation.completed",
    "analysis.completed", "evaluation.completed", "model.proposed",
    "model.rejected", "approval.granted", "approval.denied",
    "retention.executed",
}
REQUIRED_TOP_LEVEL = {
    "event_id", "event_type", "occurred_at_utc", "actor", "source",
    "pipeline", "outcome", "data_handling",
}
ALLOWED_TOP_LEVEL = REQUIRED_TOP_LEVEL | {"approval"}


def validate_event(event: Any) -> list[str]:
    """Return policy violations; an empty list means the event passed."""
    if not isinstance(event, dict):
        return ["event_not_object"]

    errors: list[str] = []
    missing = REQUIRED_TOP_LEVEL - event.keys()
    extra = event.keys() - ALLOWED_TOP_LEVEL
    if missing:
        errors.append("missing_required_fields")
    if extra:
        errors.append("unexpected_top_level_fields")

    event_id = event.get("event_id")
    if not isinstance(event_id, str) or not event_id or len(event_id) > 128:
        errors.append("invalid_event_id")

    if event.get("event_type") not in ALLOWED_EVENT_TYPES:
        errors.append("unknown_event_type")

    timestamp = event.get("occurred_at_utc")
    if not isinstance(timestamp, str) or not timestamp.endswith("Z"):
        errors.append("timestamp_not_utc")

    source = event.get("source")
    if not isinstance(source, dict):
        errors.append("invalid_source")
    elif source.get("source_type") != "synthetic":
        errors.append("source_not_synthetic")

    handling = event.get("data_handling")
    if not isinstance(handling, dict):
        errors.append("invalid_data_handling")
    else:
        if handling.get("contains_personal_data") is not False:
            errors.append("personal_data_forbidden")
        if handling.get("external_transfer") is not False:
            errors.append("external_transfer_forbidden")
        if handling.get("classification") != "synthetic":
            errors.append("non_synthetic_classification")

    outcome = event.get("outcome")
    if not isinstance(outcome, dict):
        errors.append("invalid_outcome")
    else:
        counts = [
            outcome.get("records_in"),
            outcome.get("records_accepted"),
            outcome.get("records_quarantined"),
        ]
        if any(type(value) is not int or value < 0 for value in counts):
            errors.append("invalid_record_counts")
        elif counts[0] != counts[1] + counts[2]:
            errors.append("record_count_mismatch")

    pipeline = event.get("pipeline")
    if not isinstance(pipeline, dict) or pipeline.get("schema_version") != "1.0.0":
        errors.append("unsupported_schema_version")

    approval = event.get("approval")
    if approval is not None:
        if not isinstance(approval, dict):
            errors.append("invalid_approval")
        elif approval.get("required") is True and approval.get("status") != "approved":
            errors.append("approval_gate_not_satisfied")

    return errors


def simulate(events: list[Any]) -> dict[str, Any]:
    accepted = 0
    quarantined = 0
    seen_ids: set[str] = set()
    results = []

    for index, event in enumerate(events):
        violations = validate_event(event)
        if isinstance(event, dict):
            event_id = event.get("event_id")
            if isinstance(event_id, str) and event_id in seen_ids:
                violations.append("duplicate_event_id")
            elif isinstance(event_id, str):
                seen_ids.add(event_id)

        passed = not violations
        accepted += int(passed)
        quarantined += int(not passed)
        results.append({
            "index": index,
            "event_id": event.get("event_id") if isinstance(event, dict) else None,
            "decision": "accepted" if passed else "quarantined",
            "violations": violations,
        })

    return {
        "simulation": "offline-synthetic-only",
        "events_in": len(events),
        "accepted": accepted,
        "quarantined": quarantined,
        "external_calls": 0,
        "external_transfers": 0,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input",
        nargs="?",
        default="tests/fixtures/synthetic-learning-event.json",
        help="JSON file containing one event or a JSON array of events",
    )
    args = parser.parse_args()
    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    events = payload if isinstance(payload, list) else [payload]
    print(json.dumps(simulate(events), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
