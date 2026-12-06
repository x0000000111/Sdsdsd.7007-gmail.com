"""Standards-based JSON Schema and dual-engine pipeline contract tests."""
import json
from pathlib import Path

from scripts.validate_learning_contract import validate_events

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "synthetic-learning-event.json"


def load_event():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_valid_synthetic_event_passes_schema_and_both_engines():
    result = validate_events([load_event()])
    assert result["accepted"] == 1
    assert result["quarantined"] == 0
    assert result["external_calls"] == 0
    assert result["results"][0]["schema_valid"] is True
    assert result["results"][0]["dual_validation"]["decision"] == "accepted"


def test_invalid_datetime_format_is_quarantined():
    event = load_event()
    event["occurred_at_utc"] = "not-a-dateZ"
    result = validate_events([event])
    assert result["quarantined"] == 1
    assert result["results"][0]["schema_valid"] is False


def test_unknown_nested_property_is_quarantined():
    event = load_event()
    event["actor"]["unexpected"] = "not-allowed"
    result = validate_events([event])
    assert result["quarantined"] == 1
    assert result["results"][0]["schema_valid"] is False


def test_personal_data_flag_is_rejected_by_schema_and_policy():
    event = load_event()
    event["data_handling"]["contains_personal_data"] = True
    result = validate_events([event])
    assert result["quarantined"] == 1
    assert result["results"][0]["schema_valid"] is False
    assert result["results"][0]["dual_validation"]["decision"] == "quarantined"


def test_duplicate_event_ids_are_quarantined():
    result = validate_events([load_event(), load_event()])
    assert result["accepted"] == 1
    assert result["quarantined"] == 1
    assert result["results"][1]["duplicate_event_id"] is True


def test_inconsistent_counts_are_rejected_by_policy_engine():
    event = load_event()
    event["outcome"]["records_accepted"] = 1
    result = validate_events([event])
    assert result["quarantined"] == 1
    assert result["results"][0]["dual_validation"]["decision"] == "quarantined"
