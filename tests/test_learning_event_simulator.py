"""Offline simulator policy tests using synthetic-only data."""
import json
from pathlib import Path

from scripts.simulate_learning_events import simulate, validate_event

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "synthetic-learning-event.json"


def load_fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_clean_synthetic_event_is_accepted():
    result = simulate([load_fixture()])
    assert result["accepted"] == 1
    assert result["quarantined"] == 0
    assert result["external_calls"] == 0
    assert result["external_transfers"] == 0


def test_personal_data_or_external_transfer_is_quarantined():
    event = load_fixture()
    event["data_handling"]["contains_personal_data"] = True
    result = simulate([event])
    assert result["accepted"] == 0
    assert result["quarantined"] == 1
    assert "personal_data_forbidden" in result["results"][0]["violations"]


def test_external_source_is_quarantined():
    event = load_fixture()
    event["source"]["source_type"] = "approved_external_dataset"
    assert "source_not_synthetic" in validate_event(event)


def test_inconsistent_record_counts_are_quarantined():
    event = load_fixture()
    event["outcome"]["records_accepted"] = 2
    assert "record_count_mismatch" in validate_event(event)


def test_sensitive_action_requires_approval():
    event = load_fixture()
    event["approval"] = {"required": True, "status": "pending"}
    assert "approval_gate_not_satisfied" in validate_event(event)


def test_duplicate_event_ids_are_quarantined():
    event = load_fixture()
    second = load_fixture()
    result = simulate([event, second])
    assert result["accepted"] == 1
    assert result["quarantined"] == 1
    assert "duplicate_event_id" in result["results"][1]["violations"]
