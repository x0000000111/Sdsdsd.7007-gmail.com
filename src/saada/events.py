"""Pure validation helpers for bounded, privacy-minimized internal events.

This module does not open network connections or implement an SSE endpoint.
"""
import json
import re
from datetime import datetime

EVENT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
UTC_SUFFIX_RE = re.compile(r"(?:Z|\+00:00)$")
MAX_EVENT_BYTES = 2048
MAX_SUMMARY_LENGTH = 240
EVENT_TYPES = frozenset({"status", "alert", "heartbeat"})
FORBIDDEN_KEYS = frozenset({
    "authorization", "access_token", "refresh_token", "token", "password",
    "secret", "api_key", "email", "phone", "raw_log", "raw_logs",
    "personal_data", "user_data", "credentials",
})


def _validate_timestamp(value):
    if not isinstance(value, str) or not UTC_SUFFIX_RE.search(value):
        raise ValueError("event_timestamp_must_be_utc_rfc3339")
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError("invalid_event_timestamp") from exc
    if parsed.utcoffset() is None or parsed.utcoffset().total_seconds() != 0:
        raise ValueError("event_timestamp_must_be_utc")


def _reject_sensitive_keys(value):
    if isinstance(value, dict):
        for key, nested in value.items():
            if not isinstance(key, str):
                raise ValueError("event_data_keys_must_be_strings")
            if key.lower() in FORBIDDEN_KEYS:
                raise ValueError("sensitive_event_field_not_allowed")
            _reject_sensitive_keys(nested)
    elif isinstance(value, list):
        for nested in value:
            _reject_sensitive_keys(nested)


def validate_event(event_id, event_type, data, occurred_at, max_bytes=MAX_EVENT_BYTES):
    """Validate and return a normalized event envelope or raise ValueError."""
    if not isinstance(event_id, str) or not EVENT_ID_RE.fullmatch(event_id):
        raise ValueError("invalid_event_id")
    if not isinstance(event_type, str) or event_type not in EVENT_TYPES:
        raise ValueError("unsupported_event_type")
    _validate_timestamp(occurred_at)
    if not isinstance(data, dict):
        raise ValueError("event_data_must_be_object")
    _reject_sensitive_keys(data)

    if event_type == "heartbeat":
        if data:
            raise ValueError("heartbeat_data_must_be_empty")
    elif event_type == "status":
        if set(data) - {"state", "summary"}:
            raise ValueError("unsupported_status_field")
        if not isinstance(data.get("state"), str) or data.get("state") not in {"healthy", "degraded", "unavailable"}:
            raise ValueError("invalid_status_state")
        _validate_summary(data.get("summary"))
    elif event_type == "alert":
        if set(data) - {"severity", "code", "summary"}:
            raise ValueError("unsupported_alert_field")
        if not isinstance(data.get("severity"), str) or data.get("severity") not in {"info", "warning", "critical"}:
            raise ValueError("invalid_alert_severity")
        code = data.get("code")
        if not isinstance(code, str) or not re.fullmatch(r"[A-Z0-9_]{1,64}", code):
            raise ValueError("invalid_alert_code")
        _validate_summary(data.get("summary"))

    envelope = {
        "id": event_id,
        "event": event_type,
        "data": data,
        "occurred_at": occurred_at,
    }
    try:
        encoded = json.dumps(envelope, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ValueError("event_data_must_be_json_serializable") from exc
    if not isinstance(max_bytes, int) or max_bytes <= 0 or len(encoded) > max_bytes:
        raise ValueError("event_exceeds_size_limit")
    return envelope


def _validate_summary(value):
    if (not isinstance(value, str) or not value.strip()
            or len(value) > MAX_SUMMARY_LENGTH):
        raise ValueError("invalid_event_summary")
