"""PostgreSQL task write repository.

Only call after token verification and trusted active-membership resolution.
Task mutation and its audit outbox record are committed atomically.
"""
import json
from uuid import UUID

from saada.postgres import tenant_transaction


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

    def create_task(self, tenant_id, subject_id, title, request_id,
                    description=None, priority="normal"):
        """Create one task and its audit event in a single DB transaction."""
        self._validate_task(title, description, priority, request_id)
        connection = self._connection_factory()
        with tenant_transaction(connection, tenant_id, subject_id) as cursor:
            cursor.execute(
                "INSERT INTO tasks "
                "(tenant_id, owner_subject, title, description, priority) "
                "VALUES (%s::uuid, %s, %s, %s, %s) "
                "RETURNING id::text AS id, title, description, priority, state, "
                "created_at, updated_at",
                (str(UUID(str(tenant_id))), subject_id, title.strip(),
                 description, priority),
            )
            task = self._mapping(cursor, cursor.fetchone())
            cursor.execute(
                "INSERT INTO audit_outbox "
                "(tenant_id, actor_subject, action, resource_type, resource_id, "
                "outcome, request_id, metadata) "
                "VALUES (%s::uuid, %s, %s, %s, %s, %s, %s, %s::jsonb)",
                (str(UUID(str(tenant_id))), subject_id, "task.create", "task",
                 task["id"], "succeeded", request_id,
                 json.dumps({"priority": priority}, separators=(",", ":"))),
            )
        return task
