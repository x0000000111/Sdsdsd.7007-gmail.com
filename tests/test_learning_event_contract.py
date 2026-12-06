"""Contract checks for the SAADA SSI learning/audit event schema.

These tests use only the standard library and synthetic fixture data. They do not
contact cloud services or transfer data.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schemas" / "learning-audit-event.schema.json"
FIXTURE_PATH = ROOT / "tests" / "fixtures" / "synthetic-learning-event.json"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_schema_declares_closed_event_envelope():
    schema = load_json(SCHEMA_PATH)
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == {
        "event_id", "event_type", "occurred_at_utc", "actor", "source",
        "pipeline", "outcome", "data_handling",
    }


def test_schema_requires_utc_timestamps_and_versioned_pipeline():
    schema = load_json(SCHEMA_PATH)
    assert schema["properties"]["occurred_at_utc"]["pattern"] == "Z$"
    assert schema["properties"]["pipeline"]["properties"]["schema_version"]["const"] == "1.0.0"


def test_schema_forbids_personal_data_and_external_transfer():
    handling = load_json(SCHEMA_PATH)["properties"]["data_handling"]["properties"]
    assert handling["contains_personal_data"]["const"] is False
    assert handling["external_transfer"]["const"] is False


def test_fixture_is_synthetic_and_has_no_personal_data():
    event = load_json(FIXTURE_PATH)
    assert event["source"]["source_type"] == "synthetic"
    assert event["data_handling"]["classification"] == "synthetic"
    assert event["data_handling"]["contains_personal_data"] is False
    assert event["data_handling"]["external_transfer"] is False


def test_fixture_counts_are_consistent():
    outcome = load_json(FIXTURE_PATH)["outcome"]
    assert outcome["records_in"] == (
        outcome["records_accepted"] + outcome["records_quarantined"]
    )
    assert min(outcome["records_in"], outcome["records_accepted"],
               outcome["records_quarantined"]) >= 0


def test_fixture_uses_known_event_and_approval_states():
    schema = load_json(SCHEMA_PATH)
    event = load_json(FIXTURE_PATH)
    assert event["event_type"] in schema["properties"]["event_type"]["enum"]
    assert event["approval"]["status"] in (
        schema["properties"]["approval"]["properties"]["status"]["enum"]
    )
