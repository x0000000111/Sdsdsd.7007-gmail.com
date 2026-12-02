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
