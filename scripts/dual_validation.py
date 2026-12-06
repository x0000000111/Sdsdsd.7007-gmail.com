"""Dual-engine, fail-closed validation helpers for synthetic SAADA events.

Both validators run concurrently. Historical evidence is reusable only when
all declared fingerprints match; a cache hit never bypasses the two validators.
No network, cloud, subprocess, or filesystem writes are performed here.
"""
from __future__ import annotations

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable


def canonical_event_digest(event: Any) -> str:
    payload = json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def evidence_key(
    event: Any,
    *,
    schema_version: str,
    code_revision: str,
    engine_versions: dict[str, str],
) -> str:
    identity = {
        "event_sha256": canonical_event_digest(event),
        "schema_version": schema_version,
        "code_revision": code_revision,
        "engine_versions": engine_versions,
    }
    payload = json.dumps(identity, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def is_evidence_reusable(previous: dict[str, Any], current_key: str) -> bool:
    """Exact-key match only; callers must still execute current validators."""
    return (
        isinstance(previous, dict)
        and previous.get("evidence_key") == current_key
        and previous.get("status") in {"passed", "failed"}
        and previous.get("complete") is True
    )


def _shape_engine(event: Any) -> dict[str, Any]:
    required = {
        "event_id", "event_type", "occurred_at_utc", "actor", "source",
        "pipeline", "outcome", "data_handling",
    }
    if not isinstance(event, dict):
        return {"passed": False, "findings": ["event_not_object"]}
    missing = sorted(required - event.keys())
    unexpected = sorted(event.keys() - (required | {"approval"}))
    findings = []
    if missing:
        findings.append("missing_required_fields")
    if unexpected:
        findings.append("unexpected_fields")
    if not isinstance(event.get("event_id"), str) or not event.get("event_id"):
        findings.append("invalid_event_id")
    if not isinstance(event.get("occurred_at_utc"), str) or not event["occurred_at_utc"].endswith("Z"):
        findings.append("timestamp_not_utc")
    return {"passed": not findings, "findings": findings}


def _policy_engine(event: Any) -> dict[str, Any]:
    findings = []
    if not isinstance(event, dict):
        return {"passed": False, "findings": ["event_not_object"]}
    source = event.get("source")
    handling = event.get("data_handling")
    outcome = event.get("outcome")
    pipeline = event.get("pipeline")
    if not isinstance(source, dict) or source.get("source_type") != "synthetic":
        findings.append("source_not_synthetic")
    if not isinstance(handling, dict):
        findings.append("invalid_data_handling")
    else:
        if handling.get("contains_personal_data") is not False:
            findings.append("personal_data_forbidden")
        if handling.get("external_transfer") is not False:
            findings.append("external_transfer_forbidden")
        if handling.get("classification") != "synthetic":
            findings.append("non_synthetic_classification")
    if not isinstance(pipeline, dict) or pipeline.get("schema_version") != "1.0.0":
        findings.append("unsupported_schema_version")
    if not isinstance(outcome, dict):
        findings.append("invalid_outcome")
    else:
        counts = [outcome.get(k) for k in (
            "records_in", "records_accepted", "records_quarantined"
        )]
        if any(type(value) is not int or value < 0 for value in counts):
            findings.append("invalid_record_counts")
        elif counts[0] != counts[1] + counts[2]:
            findings.append("record_count_mismatch")
    approval = event.get("approval")
    if isinstance(approval, dict) and approval.get("required") is True:
        if approval.get("status") != "approved":
            findings.append("approval_gate_not_satisfied")
    return {"passed": not findings, "findings": findings}


def run_dual_validation(
    event: Any,
    *,
    engine_a: Callable[[Any], dict[str, Any]] = _shape_engine,
    engine_b: Callable[[Any], dict[str, Any]] = _policy_engine,
) -> dict[str, Any]:
    """Run independent checks concurrently; accept only if both pass."""
    with ThreadPoolExecutor(max_workers=2) as pool:
        future_a = pool.submit(engine_a, event)
        future_b = pool.submit(engine_b, event)
        result_a = future_a.result()
        result_b = future_b.result()

    passed = result_a.get("passed") is True and result_b.get("passed") is True
    return {
        "decision": "accepted" if passed else "quarantined",
        "engine_a": result_a,
        "engine_b": result_b,
        "agreement": result_a.get("passed") is result_b.get("passed"),
        "fail_closed": True,
        "historical_cache_bypassed": False,
    }
