"""PostgreSQL task repository with atomic audit and idempotency support.

Only call after token verification and trusted active-membership resolution.
Task mutation, its audit outbox record, and an optional idempotency response
are committed atomically.
"""
import hashlib
import json
from uuid import UUID

from saada.postgres import tenant_transaction


class IdempotencyConflict(ValueError):
    """The same idempotency key was reused for a different request."""


class PostgresTaskRepository:
    """Small DB-API repository for owner-scoped task creation."""

    def __init__(self, connection_factory):
        if not callable(connection_factory):
            raise ValueError("connection_factory_required")
        self._connection_factory = connection_factory

    @staticmethod
    def _validate_task(title, description, priority, request_id):
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
            raise ValueError("invalid_title")
        if description is not None and (
            not isinstance(description, str) or len(description) > 10000
        ):
            raise ValueError("invalid_description")
        if priority not in ("low", "normal", "high"):
            raise ValueError("invalid_priority")
        if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 128:
            raise ValueError("invalid_request_id")

    @staticmethod
    def _mapping(cursor, row):
        if row is None:
            raise RuntimeError("task_insert_returned_no_row")
        if isinstance(row, dict):
            return dict(row)
        names = [column.name if hasattr(column, "name") else column[0]
                 for column in cursor.description]
        return dict(zip(names, row))

    @staticmethod
    def _idempotency_key(value):
        if not isinstance(value, str) or not 16 <= len(value) <= 128:
            raise ValueError("invalid_idempotency_key")
        return value


    @staticmethod
    def _encode_cursor(updated_at, task_id):
        import base64
        import datetime
        if isinstance(updated_at, datetime.datetime):
            timestamp = updated_at.isoformat()
        elif isinstance(updated_at, str):
            timestamp = updated_at
        else:
            raise ValueError("invalid_cursor_timestamp")
        payload = json.dumps(
            {"updated_at": timestamp, "id": str(UUID(str(task_id)))},
            sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")
        return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")

    @staticmethod
    def _decode_cursor(value):
        import base64
        import datetime
        if not isinstance(value, str) or not 1 <= len(value) <= 512:
            raise ValueError("invalid_cursor")
        try:
            padded = value + "=" * (-len(value) % 4)
            payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
            if not isinstance(payload, dict) or set(payload) != {"updated_at", "id"}:
                raise ValueError("invalid_cursor")
            timestamp = datetime.datetime.fromisoformat(payload["updated_at"].replace("Z", "+00:00"))
            if timestamp.tzinfo is None:
                raise ValueError("invalid_cursor")
            task_id = str(UUID(payload["id"]))
            return timestamp.isoformat(), task_id
        except (ValueError, TypeError, KeyError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("invalid_cursor") from exc

    def list_tasks(self, tenant_id, subject_id, limit=50, cursor=None):
        """List owner-scoped tasks using stable keyset pagination.

        Authorization/membership must be resolved before this call. Tenant and
        owner predicates are explicit in addition to FORCE RLS. Cursors are
        opaque navigation tokens, not authorization credentials.
        """
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("invalid_limit")
        tenant = str(UUID(str(tenant_id)))
        if not isinstance(subject_id, str) or not subject_id.strip() or len(subject_id) > 256:
            raise ValueError("invalid_subject_id")
        boundary = self._decode_cursor(cursor) if cursor is not None else None
        connection = self._connection_factory()
        try:
            with tenant_transaction(connection, tenant, subject_id) as db_cursor:
                base = (
                    "SELECT id::text AS id, title, description, priority, state, "
                    "created_at, updated_at FROM tasks "
                    "WHERE tenant_id = %s::uuid AND owner_subject = %s"
                )
                params = [tenant, subject_id]
                if boundary is not None:
                    base += " AND (updated_at, id) < (%s::timestamptz, %s::uuid)"
                    params.extend(boundary)
                base += " ORDER BY updated_at DESC, id DESC LIMIT %s"
                params.append(limit + 1)
                db_cursor.execute(base, tuple(params))
                rows = db_cursor.fetchall()
                items = [self._mapping(db_cursor, row) for row in rows[:limit]]
                next_cursor = None
                if len(rows) > limit and items:
                    last = items[-1]
                    next_cursor = self._encode_cursor(last["updated_at"], last["id"])
                return {"items": items, "next_cursor": next_cursor}
        finally:
            close = getattr(connection, "close", None)
            if callable(close):
                close()

    def transition_task(self, tenant_id, subject_id, task_id, next_state,
                        request_id, idempotency_key, reason=None):
        """Transition an owned task with row locking and atomic audit/replay.

        The caller must verify the identity token and resolve exactly one active
        membership before invoking this method. This method does not authorize
        roles; the API layer must enforce transition_task permission.
        """
        from saada.transitions import validate_transition

        tenant = str(UUID(str(tenant_id)))
        task = str(UUID(str(task_id)))
        if not isinstance(subject_id, str) or not subject_id.strip() or len(subject_id) > 256:
            raise ValueError("invalid_subject_id")
        if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 128:
            raise ValueError("invalid_request_id")
        key = self._idempotency_key(idempotency_key)
        if reason is not None and (
            not isinstance(reason, str) or len(reason) > 2000
        ):
            raise ValueError("invalid_reason")

        canonical = json.dumps(
            {"operation": "task.transition", "task_id": task,
             "next_state": next_state, "reason": reason},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        ).encode("utf-8")
        request_hash = hashlib.sha256(canonical).digest()

        connection = self._connection_factory()
        try:
            with tenant_transaction(connection, tenant, subject_id) as cursor:
                cursor.execute(
                    "INSERT INTO idempotency_keys "
                    "(tenant_id, subject_id, idempotency_key, request_hash, expires_at) "
                    "VALUES (%s::uuid, %s, %s, %s, now() + interval '24 hours') "
                    "ON CONFLICT (tenant_id, subject_id, idempotency_key) DO NOTHING "
                    "RETURNING idempotency_key",
                    (tenant, subject_id, key, request_hash),
                )
                reserved = cursor.fetchone()
                if reserved is None:
                    cursor.execute(
                        "SELECT request_hash, response_body FROM idempotency_keys "
                        "WHERE tenant_id = %s::uuid AND subject_id = %s "
                        "AND idempotency_key = %s FOR UPDATE",
                        (tenant, subject_id, key),
                    )
                    existing = cursor.fetchone()
                    if existing is None:
                        raise RuntimeError("idempotency_record_disappeared")
                    if isinstance(existing, dict):
                        old_hash = existing["request_hash"]
                        response_body = existing["response_body"]
                    else:
                        old_hash, response_body = existing
                    if bytes(old_hash) != request_hash:
                        raise IdempotencyConflict("idempotency_key_payload_mismatch")
                    if response_body is None:
                        raise RuntimeError("idempotency_record_incomplete")
                    return response_body

                cursor.execute(
                    "SELECT id::text AS id, state FROM tasks "
                    "WHERE tenant_id = %s::uuid AND owner_subject = %s "
                    "AND id = %s::uuid FOR UPDATE",
                    (tenant, subject_id, task),
                )
                current = cursor.fetchone()
                if current is None:
                    raise LookupError("task_not_found")
                if isinstance(current, dict):
                    current_state = current["state"]
                else:
                    current_state = current[1]
                accepted_state = validate_transition(current_state, next_state)

                cursor.execute(
                    "UPDATE tasks SET state = %s, updated_at = now() "
                    "WHERE tenant_id = %s::uuid AND owner_subject = %s "
                    "AND id = %s::uuid "
                    "RETURNING id::text AS id, title, description, priority, state, "
                    "created_at, updated_at",
                    (accepted_state, tenant, subject_id, task),
                )
                updated = self._mapping(cursor, cursor.fetchone())
                cursor.execute(
                    "INSERT INTO audit_outbox "
                    "(tenant_id, actor_subject, action, resource_type, resource_id, "
                    "outcome, request_id, metadata) "
                    "VALUES (%s::uuid, %s, %s, %s, %s, %s, %s, %s::jsonb)",
                    (tenant, subject_id, "task.transition", "task", task,
                     "succeeded", request_id,
                     json.dumps({"from_state": current_state,
                                 "to_state": accepted_state, "reason": reason},
                                separators=(",", ":"), ensure_ascii=False)),
                )
                response_json = json.dumps(updated, default=str, separators=(",", ":"))
                cursor.execute(
                    "UPDATE idempotency_keys SET response_status = 200, "
                    "response_body = %s::jsonb "
                    "WHERE tenant_id = %s::uuid AND subject_id = %s "
                    "AND idempotency_key = %s",
                    (response_json, tenant, subject_id, key),
                )
        finally:
            close = getattr(connection, "close", None)
            if callable(close):
                close()
        return updated

    def create_task(self, tenant_id, subject_id, title, request_id,
                    description=None, priority="normal", idempotency_key=None):
        """Create a task, atomically recording audit and optional replay data.

        When idempotency_key is supplied, identical retries return the stored
        response; a key reused with a different payload raises
        IdempotencyConflict. Expired records remain reserved until a separate
        retention cleanup deletes them, avoiding implicit key reuse races.
        """
        self._validate_task(title, description, priority, request_id)
        tenant = str(UUID(str(tenant_id)))
        normalized_title = title.strip()
        key = None
        request_hash = None
        if idempotency_key is not None:
            key = self._idempotency_key(idempotency_key)
            canonical = json.dumps(
                {"title": normalized_title, "description": description,
                 "priority": priority},
                sort_keys=True, separators=(",", ":"), ensure_ascii=False,
            ).encode("utf-8")
            request_hash = hashlib.sha256(canonical).digest()

        connection = self._connection_factory()
        try:
            with tenant_transaction(connection, tenant, subject_id) as cursor:
                if key is not None:
                    cursor.execute(
                        "INSERT INTO idempotency_keys "
                        "(tenant_id, subject_id, idempotency_key, request_hash, expires_at) "
                        "VALUES (%s::uuid, %s, %s, %s, now() + interval '24 hours') "
                        "ON CONFLICT (tenant_id, subject_id, idempotency_key) DO NOTHING "
                        "RETURNING idempotency_key",
                        (tenant, subject_id, key, request_hash),
                    )
                    reserved = cursor.fetchone()
                    if reserved is None:
                        cursor.execute(
                            "SELECT request_hash, response_body FROM idempotency_keys "
                            "WHERE tenant_id = %s::uuid AND subject_id = %s "
                            "AND idempotency_key = %s FOR UPDATE",
                            (tenant, subject_id, key),
                        )
                        existing = cursor.fetchone()
                        if existing is None:
                            raise RuntimeError("idempotency_record_disappeared")
                        if isinstance(existing, dict):
                            old_hash = existing["request_hash"]
                            response_body = existing["response_body"]
                        else:
                            old_hash, response_body = existing
                        if bytes(old_hash) != request_hash:
                            raise IdempotencyConflict("idempotency_key_payload_mismatch")
                        if response_body is None:
                            raise RuntimeError("idempotency_record_incomplete")
                        return response_body

                cursor.execute(
                    "INSERT INTO tasks "
                    "(tenant_id, owner_subject, title, description, priority) "
                    "VALUES (%s::uuid, %s, %s, %s, %s) "
                    "RETURNING id::text AS id, title, description, priority, state, "
                    "created_at, updated_at",
                    (tenant, subject_id, normalized_title, description, priority),
                )
                task = self._mapping(cursor, cursor.fetchone())
                cursor.execute(
                    "INSERT INTO audit_outbox "
                    "(tenant_id, actor_subject, action, resource_type, resource_id, "
                    "outcome, request_id, metadata) "
                    "VALUES (%s::uuid, %s, %s, %s, %s, %s, %s, %s::jsonb)",
                    (tenant, subject_id, "task.create", "task",
                     task["id"], "succeeded", request_id,
                     json.dumps({"priority": priority}, separators=(",", ":"))),
                )
                if key is not None:
                    response_json = json.dumps(task, default=str, separators=(",", ":"))
                    cursor.execute(
                        "UPDATE idempotency_keys SET response_status = 201, "
                        "response_body = %s::jsonb "
                        "WHERE tenant_id = %s::uuid AND subject_id = %s "
                        "AND idempotency_key = %s",
                        (response_json, tenant, subject_id, key),
                    )
        finally:
            close = getattr(connection, "close", None)
            if callable(close):
                close()
        return task
