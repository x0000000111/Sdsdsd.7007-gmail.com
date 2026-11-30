"""Minimal audit-event contract; deliberately performs no persistence or I/O."""

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class AuditEvent:
    """A small audit record using opaque identifiers and bounded text fields."""

    event_id: str
    timestamp: str
    actor_id: str
    action: str
    outcome: str
    reason_code: str


def _validate_timestamp(value: str) -> None:
    """Require an ISO-8601 timestamp with an explicit UTC offset."""
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("timestamp must be a valid ISO-8601 timestamp") from exc

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must include an explicit UTC offset")


def create_audit_event(
    *,
    event_id: str,
    timestamp: str,
    actor_id: str,
    action: str,
    outcome: str,
    reason_code: str,
) -> AuditEvent:
    """Validate and create an event without accepting arbitrary payload data.

    Callers should use opaque actor IDs, never email addresses, credentials,
    tokens, request bodies, or other unnecessary personal information.
    """
    values = {
        "event_id": event_id,
        "timestamp": timestamp,
        "actor_id": actor_id,
        "action": action,
        "outcome": outcome,
        "reason_code": reason_code,
    }
    for field, value in values.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} must be a non-empty string")
        if len(value) > 200:
            raise ValueError(f"{field} exceeds 200 characters")

    _validate_timestamp(timestamp.strip())

    if outcome.strip() not in {"allowed", "denied", "success", "failure"}:
        raise ValueError("outcome is not a supported audit outcome")

    return AuditEvent(**{key: value.strip() for key, value in values.items()})


def audit_payload(event: AuditEvent) -> dict[str, Any]:
    """Return a JSON-compatible payload containing only defined event fields."""
    return asdict(event)
