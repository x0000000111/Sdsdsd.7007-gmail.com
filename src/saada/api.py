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
from .policy import evaluate_action
from .storage import TaskRepository
from .tasks import TaskState, task_payload

_MAX_BODY = 16 * 1024
_TASK_ID = re.compile(r"^[A-Za-z0-9._:-]{1,100}$")


class SaadaApplication:
    """WSGI application exposing health and authenticated task endpoints."""

    def __init__(self, repository: TaskRepository, token: str) -> None:
        if not isinstance(token, str) or len(token) < 32:
            raise ValueError("API token must contain at least 32 characters")
        self.repository = repository
        self._token = token

    @staticmethod
    def _response(start_response, status, payload):
        body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        start_response(
            f"{status.value} {status.phrase}",
            [
                ("Content-Type", "application/json; charset=utf-8"),
                ("Content-Length", str(len(body))),
                ("Cache-Control", "no-store"),
                ("X-Content-Type-Options", "nosniff"),
            ],
        )
        return [body]

    @staticmethod
    def _read_json(environ):
        if environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower() != "application/json":
            raise ValueError("content_type_must_be_application_json")
        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
        except ValueError as exc:
            raise ValueError("invalid_content_length") from exc
        if length < 1 or length > _MAX_BODY:
            raise ValueError("request_body_size_invalid")
        raw = environ["wsgi.input"].read(length)
        if len(raw) != length:
            raise ValueError("incomplete_request_body")
        try:
            value = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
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
        scheme, _, supplied = auth.partition(" ")
        if scheme.lower() != "bearer" or not supplied or not hmac.compare_digest(supplied, self._token):
            return self._response(
                start_response,
                HTTPStatus.UNAUTHORIZED,
                {"error": "unauthorized", "message": "Valid bearer token required"},
            )

        routes = {
            ("GET", "/v1/tasks"): "task.read",
            ("POST", "/v1/tasks"): "task.create",
        }
        action = routes.get((method, path))
        match = re.fullmatch(r"/v1/tasks/([^/]+)", path) if method == "GET" else None
        transition = re.fullmatch(r"/v1/tasks/([^/]+)/transitions", path) if method == "POST" else None
        if match:
            action = "task.read"
        elif transition:
            action = "task.transition"

        if action is None:
            return self._response(
                start_response, HTTPStatus.NOT_FOUND,
                {"error": "not_found", "message": "Route not found"},
            )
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


def create_app(database_path=None, token=None):
    """Build the local API from explicit arguments or environment settings."""
    configured_token = token if token is not None else os.environ.get("SAADA_API_TOKEN", "")
    configured_db = database_path if database_path is not None else os.environ.get(
        "SAADA_DATABASE_PATH", "saada.sqlite3"
    )
    return SaadaApplication(TaskRepository(configured_db), configured_token)
