"""Direct, read-only Google Cloud Resource Manager connector.

Uses Application Default Credentials (ADC). This module exposes no mutation
methods and sends requests only to the fixed Resource Manager v3 project GET
endpoint. It never provisions resources or changes IAM/billing settings.
"""
from __future__ import annotations

import re
from typing import Any

_SCOPE = "https://www.googleapis.com/auth/cloud-platform.read-only"
_ENDPOINT = "https://cloudresourcemanager.googleapis.com/v3/projects/{project_id}"
_PROJECT_ID = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")


class GoogleCloudReadOnlyConnector:
    """Read basic metadata for one explicitly configured Google Cloud project."""

    def __init__(self, project_id: str, *, session: Any | None = None) -> None:
        if not isinstance(project_id, str) or not _PROJECT_ID.fullmatch(project_id):
            raise ValueError("invalid_google_cloud_project_id")
        self.project_id = project_id
        if session is None:
            try:
                import google.auth
                from google.auth.transport.requests import AuthorizedSession
            except ImportError as exc:
                raise RuntimeError(
                    "install requirements-google-cloud.txt to enable Google Cloud access"
                ) from exc
            credentials, _ = google.auth.default(scopes=[_SCOPE])
            session = AuthorizedSession(credentials)
        self._session = session

    def get_project(self) -> dict[str, Any]:
        """Fetch project metadata using HTTP GET only; never changes cloud state."""
        response = self._session.get(
            _ENDPOINT.format(project_id=self.project_id),
            timeout=15,
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict):
            raise ValueError("invalid_google_cloud_project_response")
        returned_id = payload.get("projectId")
        if returned_id is not None and returned_id != self.project_id:
            raise ValueError("google_cloud_project_mismatch")
        return payload
