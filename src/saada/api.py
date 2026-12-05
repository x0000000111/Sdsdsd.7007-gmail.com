"""WSGI API with verified identity and authoritative tenant membership."""
import json
import uuid
from .policy import is_allowed


class SaadaApplication:
    def __init__(self, repository, identity_verifier=None, identity_project_id=None,
                 audit_log=None, membership_resolver=None, identity_tenant_key=None):
        self.repository = repository
        self._identity_verifier = identity_verifier
        self._identity_project_id = identity_project_id
        self._audit_log = audit_log
        self._membership_resolver = membership_resolver
        self._identity_tenant_key = identity_tenant_key

    def _audit(self, claims, action, outcome, *, tenant_id=None, request_id=None):
        if hasattr(self.repository, "append_audit_event"):
            if tenant_id is None or request_id is None:
                raise RuntimeError("audit_context_unavailable")
            self.repository.append_audit_event(
                tenant_id=tenant_id, actor_subject=claims["sub"],
                action=action, outcome=outcome, request_id=request_id,
                resource_type="api_request",
            )
            return
        if self._audit_log is None:
            raise RuntimeError("audit_unavailable")
        self._audit_log.append(
            actor=claims["sub"], action=action,
            resource="/v1/tasks", outcome=outcome,
        )

    def _response(self, start_response, status, payload):
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        start_response(status, [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
        ])
        return [body]

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/")
        if path == "/health" and method == "GET":
            return self._response(start_response, "200 OK", {"status": "ok"})
        if path != "/v1/tasks" or method not in {"GET", "POST"}:
            return self._response(start_response, "404 Not Found", {"error": "not_found"})

        auth = environ.get("HTTP_AUTHORIZATION", "")
        if not auth.startswith("Bearer ") or self._identity_verifier is None:
            return self._response(start_response, "401 Unauthorized", {"error": "unauthorized"})
        token = auth[7:].strip()
        if not token:
            return self._response(start_response, "401 Unauthorized", {"error": "unauthorized"})
        try:
            claims = self._identity_verifier.verify(token)
        except Exception:
            return self._response(start_response, "401 Unauthorized", {"error": "invalid_identity"})
        if not isinstance(claims, dict):
            return self._response(start_response, "401 Unauthorized", {"error": "invalid_identity"})
        expected_project = self._identity_project_id
        expected_issuer = "https://securetoken.google.com/" + str(expected_project)
        if (not expected_project or claims.get("iss") != expected_issuer
                or claims.get("aud") != expected_project
                or not isinstance(claims.get("sub"), str) or not claims.get("sub").strip()):
            return self._response(start_response, "401 Unauthorized", {"error": "identity_claims_invalid"})

        # A token proves identity, not tenant membership or application role.
        # Membership must be resolved from the authoritative database on every request.
        if self._membership_resolver is None or not self._identity_tenant_key:
            return self._response(
                start_response, "503 Service Unavailable",
                {"error": "membership_resolver_unavailable"},
            )
        try:
            membership = self._membership_resolver.resolve_active_membership(
                self._identity_tenant_key, claims["sub"]
            )
        except Exception:
            return self._response(
                start_response, "503 Service Unavailable",
                {"error": "membership_lookup_unavailable"},
            )
        if not isinstance(membership, dict):
            return self._response(start_response, "403 Forbidden", {"error": "active_membership_required"})
        tenant_id, role = membership.get("tenant_id"), membership.get("role")
        if (not isinstance(tenant_id, str) or not tenant_id.strip()
                or role not in {"reader", "operator", "security_reviewer", "tenant_admin"}):
            return self._response(start_response, "403 Forbidden", {"error": "membership_invalid"})

        request_id = environ.get("HTTP_X_REQUEST_ID") or str(uuid.uuid4())

        if method == "GET":
            try:
                if not is_allowed(role, "list_tasks"):
                    self._audit(claims, "list_tasks", "denied", tenant_id=tenant_id, request_id=request_id)
                    return self._response(start_response, "403 Forbidden", {"error": "action_denied"})
                self._audit(claims, "list_tasks", "authorized", tenant_id=tenant_id, request_id=request_id)
            except Exception:
                return self._response(
                    start_response, "503 Service Unavailable",
                    {"error": "audit_unavailable"},
                )
            try:
                if hasattr(self.repository, "list_for_tenant_owner"):
                    tasks = self.repository.list_for_tenant_owner(tenant_id, claims["sub"])
                else:
                    tasks = self.repository.list_for_owner(claims["sub"])
            except Exception:
                try:
                    self._audit(claims, "list_tasks", "failed", tenant_id=tenant_id, request_id=request_id)
                except Exception:
                    return self._response(
                        start_response, "503 Service Unavailable",
                        {"error": "audit_unavailable_after_read"},
                    )
                return self._response(
                    start_response, "500 Internal Server Error",
                    {"error": "task_listing_failed"},
                )
            try:
                self._audit(claims, "list_tasks", "succeeded", tenant_id=tenant_id, request_id=request_id)
            except Exception:
                return self._response(
                    start_response, "503 Service Unavailable",
                    {"error": "audit_unavailable_after_read"},
                )
            return self._response(start_response, "200 OK", {"tasks": tasks})

        if not is_allowed(role, "create_task"):
            try:
                self._audit(claims, "create_task", "denied", tenant_id=tenant_id, request_id=request_id)
            except Exception:
                return self._response(
                    start_response, "503 Service Unavailable",
                    {"error": "audit_unavailable"},
                )
            return self._response(start_response, "403 Forbidden", {"error": "action_denied"})
        try:
            content_type = environ.get("CONTENT_TYPE", "").split(";", 1)[0].strip().lower()
            if content_type != "application/json":
                raise ValueError("application_json_required")
            try:
                length = int(environ.get("CONTENT_LENGTH") or 0)
            except (TypeError, ValueError):
                raise ValueError("invalid_content_length") from None
            if length <= 0 or length > 65536:
                raise ValueError("invalid_content_length")
            raw = environ["wsgi.input"].read(length)
            if len(raw) != length:
                raise ValueError("incomplete_request_body")
            payload = json.loads(raw.decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("invalid_json_object")
            if "saada_role" in payload or "role" in payload:
                raise ValueError("role_claim_not_accepted")
            title = payload.get("title")
            if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
                raise ValueError("invalid_title")

            if hasattr(self.repository, "create_task_with_audit"):
                if "task_id" in payload:
                    raise ValueError("task_id_is_server_assigned")
                idempotency_key = environ.get("HTTP_IDEMPOTENCY_KEY", "")
                if not isinstance(idempotency_key, str) or not 16 <= len(idempotency_key) <= 128:
                    raise ValueError("idempotency_key_required")
                result = self.repository.create_task_with_audit(
                    tenant_id=tenant_id, owner_subject=claims["sub"],
                    title=title.strip(), idempotency_key=idempotency_key,
                    request_id=request_id,
                )
                status_code = int(result["status"])
                status_text = "201 Created" if status_code == 201 else "200 OK"
                return self._response(start_response, status_text, result["body"])

            task_id = payload.get("task_id")
            if not isinstance(task_id, str) or not task_id.strip() or len(task_id.strip()) > 128:
                raise ValueError("invalid_task_id")
            try:
                self._audit(claims, "create_task", "authorized", tenant_id=tenant_id, request_id=request_id)
            except Exception:
                return self._response(
                    start_response, "503 Service Unavailable",
                    {"error": "audit_unavailable"},
                )
            task = self.repository.create(claims["sub"], task_id.strip(), title.strip())
            try:
                self._audit(claims, "create_task", "succeeded", tenant_id=tenant_id, request_id=request_id)
            except Exception:
                return self._response(
                    start_response, "503 Service Unavailable",
                    {"error": "audit_unavailable_after_write"},
                )
            return self._response(start_response, "201 Created", {"task": task})
        except Exception as exc:
            from .postgres import IdempotencyConflict
            if isinstance(exc, IdempotencyConflict):
                try:
                    self._audit(claims, "create_task", "denied",
                                tenant_id=tenant_id, request_id=request_id)
                except Exception:
                    return self._response(start_response, "503 Service Unavailable",
                                          {"error": "audit_unavailable"})
                return self._response(start_response, "409 Conflict",
                                      {"error": "idempotency_conflict"})
            if isinstance(exc, ValueError):
                try:
                    self._audit(claims, "create_task", "failed", tenant_id=tenant_id, request_id=request_id)
                except Exception:
                    return self._response(start_response, "503 Service Unavailable",
                                          {"error": "audit_unavailable"})
                return self._response(start_response, "400 Bad Request", {"error": str(exc)})
            if hasattr(self.repository, "create_task_with_audit"):
                return self._response(start_response, "503 Service Unavailable",
                                      {"error": "transaction_failed"})
            try:
                self._audit(claims, "create_task", "failed")
            except Exception:
                return self._response(start_response, "503 Service Unavailable",
                                      {"error": "audit_unavailable"})
            return self._response(start_response, "500 Internal Server Error",
                                  {"error": "task_creation_failed"})
