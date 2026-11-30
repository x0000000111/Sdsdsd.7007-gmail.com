"""Minimal audit-event contract; deliberately performs no persistence or I/O."""

from dataclasses import asdict, dataclass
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

    if outcome not in {"allowed", "denied", "success", "failure"}:
        raise ValueError("outcome is not a supported audit outcome")

    return AuditEvent(**{key: value.strip() for key, value in values.items()})


def audit_payload(event: AuditEvent) -> dict[str, Any]:
    """Return a JSON-compatible payload containing only defined event fields."""
    return asdict(event)
