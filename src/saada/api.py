"""Minimal local WSGI API for SAADA task management.

This is a development/local-network prototype, not a production edge server.
It uses one shared bearer token, so it does not provide per-user identity,
roles, tenant isolation, or independent human approvals. Put it behind a
hardened identity-aware gateway before any multi-user or cloud deployment.
"""

import hmac
import json
import os
import re
from http import HTTPStatus
from urllib.parse import unquote

from .core import status_payload
from .identity import TokenVerificationError, authenticate_bearer, authorize
from .firebase_identity import FirebaseAdminTokenVerifier
from .policy import evaluate_action
from .storage import TaskRepository
from .tasks import TaskState, task_payload

_MAX_BODY = 16 * 1024
_TASK_ID = re.compile(r"^[A-Za-z0-9._:-]{1,100}$")
_CONTENT_LENGTH = re.compile(r"^[0-9]{1,6}$")


def _unique_object(pairs):
    """Reject duplicate JSON object keys instead of silently taking the last."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def _reject_json_constant(value):
    """Reject non-standard JSON constants such as NaN and Infinity."""
    raise ValueError("invalid_json_constant")


class SaadaApplication:
    """WSGI application exposing health and authenticated task endpoints."""

    def __init__(self, repository: TaskRepository, token: str | None = None, identity_verifier=None, identity_project_id=None) -> None:
        if identity_verifier is None and (not isinstance(token, str) or len(token) < 32):
            raise ValueError("API token must contain at least 32 characters in local-token mode")
        if identity_verifier is not None and token is not None:
            raise ValueError("Choose either Identity Platform or local-token mode, not both")
        self.repository = repository
        self._token = token
        self._identity_verifier = identity_verifier
        self._identity_project_id = identity_project_id

    @staticmethod
    def _response(start_response, status, payload, extra_headers=()):
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        headers = [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
        ]
        headers.extend(extra_headers)
        start_response(f"{status.value} {status.phrase}", headers)
        return [body]

    @staticmethod
    def _read_json(environ):
        if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
            raise ValueError("content_type_must_be_application_json")
        raw_length = environ.get("CONTENT_LENGTH", "")
        if not isinstance(raw_length, str) or not _CONTENT_LENGTH.fullmatch(raw_length):
            raise ValueError("invalid_content_length")
        length = int(raw_length)
        if length < 1 or length > _MAX_BODY:
            raise ValueError("request_body_size_invalid")
        raw = environ["wsgi.input"].read(length)
        if len(raw) != length:
            raise ValueError("incomplete_request_body")
        try:
            value = json.loads(
                raw.decode("utf-8"),
                object_pairs_hook=_unique_object,
                parse_constant=_reject_json_constant,
            )
        except (UnicodeDecodeError, ValueError) as exc:
            raise ValueError("invalid_json") from exc
        if not isinstance(value, dict):
            raise ValueError("json_object_required")
        return value

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")

        if method == "GET" and path == "/health":
            core = status_payload()
            payload = {"status": "ok", "version": core["version"]}
            return self._response(start_response, HTTPStatus.OK, payload)

        auth = environ.get("HTTP_AUTHORIZATION", "")
        principal = None
        if self._identity_verifier is not None:
            try:
                principal = authenticate_bearer(
                    auth,
                    verifier=self._identity_verifier,
                    expected_issuer=f"https://securetoken.google.com/{self._identity_project_id}",
                    expected_audience=self._identity_project_id,
                )
            except (TokenVerificationError, ValueError):
                return self._response(
                    start_response, HTTPStatus.UNAUTHORIZED,
                    {"error": "unauthorized", "message": "Valid identity credential required"},
                    extra_headers=(("WWW-Authenticate", "Bearer"),),
                )
        else:
            scheme, _, supplied = auth.partition(" ")
            if scheme.lower() != "bearer" or not supplied or not hmac.compare_digest(supplied, self._token):
                return self._response(
                    start_response,
                    HTTPStatus.UNAUTHORIZED,
                    {"error": "unauthorized", "message": "Valid bearer token required"},
                    extra_headers=(("WWW-Authenticate", "Bearer"),),
                )

        routes = {
            ("GET", "/v1/tasks"): "task.read",
            ("POST", "/v1/tasks"): "task.create",
        }
        task_item = re.fullmatch(r"/v1/tasks/([^/]+)", path)
        task_transition = re.fullmatch(r"/v1/tasks/([^/]+)/transitions", path)
        if task_item:
            if method != "GET":
                return self._response(
                    start_response, HTTPStatus.METHOD_NOT_ALLOWED,
                    {"error": "method_not_allowed", "message": "Method not allowed"},
                    extra_headers=(("Allow", "GET"),),
                )
            match = task_item
            transition = None
            action = "task.read"
        elif task_transition:
            if method != "POST":
                return self._response(
                    start_response, HTTPStatus.METHOD_NOT_ALLOWED,
                    {"error": "method_not_allowed", "message": "Method not allowed"},
                    extra_headers=(("Allow", "POST"),),
                )
            match = None
            transition = task_transition
            action = "task.transition"
        else:
            match = None
            transition = None
            action = routes.get((method, path))
            if action is None and path == "/v1/tasks":
                return self._response(
                    start_response, HTTPStatus.METHOD_NOT_ALLOWED,
                    {"error": "method_not_allowed", "message": "Method not allowed"},
                    extra_headers=(("Allow", "GET, POST"),),
                )

        if action is None:
            return self._response(
                start_response, HTTPStatus.NOT_FOUND,
                {"error": "not_found", "message": "Route not found"},
            )
        if principal is not None:
            decision = authorize(principal, role=principal.role, action=action)
        else:
            decision = evaluate_action(action)
        if not decision.allowed:
            return self._response(
                start_response, HTTPStatus.FORBIDDEN,
                {"error": "forbidden", "message": "Action denied by local policy"},
            )

        try:
            if method == "GET" and path == "/v1/tasks":
                return self._response(
                    start_response, HTTPStatus.OK,
                    {"items": [task_payload(task) for task in self.repository.list()]},
                )
            if method == "POST" and path == "/v1/tasks":
                data = self._read_json(environ)
                if set(data) - {"task_id", "title", "description", "priority"}:
                    raise ValueError("unknown_fields")
                if not {"task_id", "title"} <= set(data):
                    raise ValueError("task_id_and_title_required")
                task = self.repository.create(
                    task_id=data["task_id"], title=data["title"],
                    description=data.get("description", ""),
                    priority=data.get("priority", 3),
                )
                return self._response(start_response, HTTPStatus.CREATED, task_payload(task))
            if match:
                task_id = unquote(match.group(1))
                if not _TASK_ID.fullmatch(task_id):
                    return self._response(start_response, HTTPStatus.BAD_REQUEST,
                        {"error": "invalid_task_id", "message": "Task ID format is invalid"})
                task = self.repository.get(task_id)
                if task is None:
                    return self._response(start_response, HTTPStatus.NOT_FOUND,
                        {"error": "not_found", "message": "Task not found"})
                return self._response(start_response, HTTPStatus.OK, task_payload(task))
            if transition:
                task_id = unquote(transition.group(1))
                if not _TASK_ID.fullmatch(task_id):
                    raise ValueError("invalid_task_id")
                data = self._read_json(environ)
                if set(data) != {"state"}:
                    raise ValueError("state_field_required")
                updated = self.repository.transition(task_id, TaskState(data["state"]))
                return self._response(start_response, HTTPStatus.OK, task_payload(updated))
        except KeyError:
            return self._response(start_response, HTTPStatus.NOT_FOUND,
                {"error": "not_found", "message": "Task not found"})
        except (ValueError, TypeError) as exc:
            return self._response(start_response, HTTPStatus.BAD_REQUEST,
                {"error": "bad_request", "message": str(exc)[:160]})
        except Exception:
            return self._response(start_response, HTTPStatus.CONFLICT,
                {"error": "conflict", "message": "Request could not be completed"})
        return self._response(start_response, HTTPStatus.NOT_FOUND,
            {"error": "not_found", "message": "Route not found"})


def create_app(database_path=None, token=None, identity_verifier=None, identity_project_id=None):
    """Build the API in explicit local-token or Identity Platform mode.

    Identity Platform mode is opt-in and never falls back to the shared token.
    """
    auth_mode = os.environ.get("SAADA_AUTH_MODE", "local_token")
    if auth_mode not in {"local_token", "identity_platform"}:
        raise ValueError("SAADA_AUTH_MODE must be local_token or identity_platform")
    if auth_mode == "identity_platform":
        if token is not None:
            raise ValueError("Do not supply SAADA_API_TOKEN in Identity Platform mode")
        configured_project = identity_project_id or os.environ.get("GOOGLE_CLOUD_PROJECT")
        if not configured_project:
            raise ValueError("GOOGLE_CLOUD_PROJECT is required for Identity Platform mode")
        verifier = identity_verifier or FirebaseAdminTokenVerifier(configured_project)
        configured_token = None
    else:
        if identity_verifier is not None:
            raise ValueError("Identity verifier requires SAADA_AUTH_MODE=identity_platform")
        configured_project = None
        configured_token = token if token is not None else os.environ.get("SAADA_API_TOKEN", "")
        if not isinstance(configured_token, str) or len(configured_token) < 32:
            raise ValueError("API token must contain at least 32 characters")
    configured_db = database_path if database_path is not None else os.environ.get(
        "SAADA_DATABASE_PATH", "saada.sqlite3"
    )
    repository = TaskRepository(configured_db)
    try:
        return SaadaApplication(repository, configured_token, verifier if auth_mode == "identity_platform" else None, configured_project)
    except Exception:
        repository.close()
        raise
