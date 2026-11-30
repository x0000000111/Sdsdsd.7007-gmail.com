"""Small, dependency-free core status contract for SAADA.

This module deliberately performs no network, filesystem, or cloud operations.
It is a stable starting point for later capability modules.
"""

from dataclasses import asdict, dataclass
from typing import Any


@dataclass(frozen=True)
class ServiceStatus:
    """Describes the local core's identity and current readiness."""

    name: str
    version: str
    state: str
    capabilities: tuple[str, ...]


def get_status() -> ServiceStatus:
    """Return deterministic status without exposing secrets or user data."""
    return ServiceStatus(
        name="SAADA",
        version="0.1.0",
        state="foundation",
        capabilities=("status",),
    )


def status_payload() -> dict[str, Any]:
    """Return a JSON-compatible status payload."""
    status = get_status()
    payload = asdict(status)
    payload["capabilities"] = list(status.capabilities)
    return payload
