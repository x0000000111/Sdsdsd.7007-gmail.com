"""Tests for dual-engine validation and exact-match historical evidence."""
import json
from pathlib import Path

from scripts.dual_validation import (
    evidence_key,
    is_evidence_reusable,
    run_dual_validation,
)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "synthetic-learning-event.json"


def event():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_both_engines_accept_clean_synthetic_event():
    result = run_dual_validation(event())
    assert result["decision"] == "accepted"
    assert result["engine_a"]["passed"] is True
    assert result["engine_b"]["passed"] is True
    assert result["agreement"] is True


def test_policy_engine_rejects_external_transfer_even_if_shape_passes():
    item = event()
    item["data_handling"]["external_transfer"] = True
    result = run_dual_validation(item)
    assert result["decision"] == "quarantined"
    assert result["engine_a"]["passed"] is True
    assert result["engine_b"]["passed"] is False


def test_any_engine_failure_fails_closed():
    item = event()
    result = run_dual_validation(
        item,
        engine_a=lambda _: {"passed": True, "findings": []},
        engine_b=lambda _: {"passed": False, "findings": ["independent_check_failed"]},
    )
    assert result["decision"] == "quarantined"
    assert result["fail_closed"] is True


def test_evidence_key_is_deterministic_for_same_inputs():
    args = {
        "schema_version": "1.0.0",
        "code_revision": "abc123",
        "engine_versions": {"a": "1", "b": "1"},
    }
    assert evidence_key(event(), **args) == evidence_key(event(), **args)


def test_evidence_key_changes_when_code_or_engine_version_changes():
    base = {
        "schema_version": "1.0.0",
        "code_revision": "abc123",
        "engine_versions": {"a": "1", "b": "1"},
    }
    original = evidence_key(event(), **base)
    changed = {**base, "code_revision": "def456"}
    assert evidence_key(event(), **changed) != original


def test_historical_evidence_requires_exact_key_and_complete_status():
    key = evidence_key(
        event(), schema_version="1.0.0", code_revision="abc123",
        engine_versions={"a": "1", "b": "1"},
    )
    record = {"evidence_key": key, "status": "passed", "complete": True}
    assert is_evidence_reusable(record, key) is True
    assert is_evidence_reusable(record, "different") is False
    assert is_evidence_reusable({**record, "complete": False}, key) is False
