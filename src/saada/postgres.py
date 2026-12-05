"""PostgreSQL task writes with transactional idempotency and audit outbox.

The caller must pass tenant_id and subject_id from the trusted membership
resolver and verified identity token, never from request JSON.
"""
import hashlib
import json


class IdempotencyConflict(ValueError):
    """The same idempotency key was reused for a different request."""


class PostgresMembershipResolver:
    """Uses a separate resolver-only connection identity (EXECUTE-only role)."""

    def __init__(self, connection_factory):
        if not callable(connection_factory):
            raise TypeError("connection_factory_required")
        self._connection_factory = connection_factory

    def resolve_active_membership(self, tenant_external_key, verified_subject):
        if not isinstance(tenant_external_key, str) or not tenant_external_key.strip():
            raise ValueError("tenant_external_key_required")
        if not isinstance(verified_subject, str) or not verified_subject.strip():
            raise ValueError("verified_subject_required")
        connection = self._connection_factory()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT tenant_id, role FROM public.resolve_active_membership(%s, %s)",
                (tenant_external_key, verified_subject),
            )
            row = cursor.fetchone()
            connection.commit()
            if row is None:
                return None
            return {"tenant_id": str(row[0]), "role": row[1]}
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()


class PostgresTaskRepository:
    def __init__(self, connection_factory, *, idempotency_ttl_seconds=86400):
        if not callable(connection_factory):
            raise TypeError("connection_factory_required")
        if not isinstance(idempotency_ttl_seconds, int) or idempotency_ttl_seconds < 60:
            raise ValueError("invalid_idempotency_ttl")
        self._connection_factory = connection_factory
        self._idempotency_ttl_seconds = idempotency_ttl_seconds

    def list_for_tenant_owner(self, tenant_id, owner_subject):
        """List tasks for one verified tenant/subject pair under RLS."""
        if not isinstance(owner_subject, str) or not owner_subject.strip():
            raise ValueError("owner_subject_required")
        connection = self._connection_factory()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute("BEGIN")
            cursor.execute(
                "SELECT set_config('app.tenant_id', %s, true), "
                "set_config('app.subject_id', %s, true)",
                (str(tenant_id), owner_subject.strip()),
            )
            cursor.execute(
                """SELECT id, title, description, priority, state, created_at, updated_at
                   FROM public.tasks
                   WHERE tenant_id = %s AND owner_subject = %s
                   ORDER BY created_at, id""",
                (tenant_id, owner_subject.strip()),
            )
            rows = cursor.fetchall()
            connection.commit()
            return [
                {
                    "id": str(row[0]), "title": row[1], "description": row[2],
                    "priority": row[3], "state": row[4],
                    "created_at": row[5].isoformat() if hasattr(row[5], "isoformat") else str(row[5]),
                    "updated_at": row[6].isoformat() if hasattr(row[6], "isoformat") else str(row[6]),
                }
                for row in rows
            ]
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def create_task_with_audit(
        self, *, tenant_id, owner_subject, title, idempotency_key, request_id
    ):
        """Create task + idempotency response + audit outbox in one DB transaction."""
        if not isinstance(owner_subject, str) or not owner_subject.strip():
            raise ValueError("owner_subject_required")
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 200:
            raise ValueError("invalid_title")
        if not isinstance(idempotency_key, str) or not 16 <= len(idempotency_key) <= 128:
            raise ValueError("invalid_idempotency_key")
        if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 256:
            raise ValueError("invalid_request_id")

        subject = owner_subject.strip()
        normalized_title = title.strip()
        canonical = json.dumps(
            {"title": normalized_title}, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        request_hash = hashlib.sha256(canonical).digest()
        connection = self._connection_factory()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute("BEGIN")
            cursor.execute(
                "SELECT set_config('app.tenant_id', %s, true), "
                "set_config('app.subject_id', %s, true)",
                (str(tenant_id), subject),
            )

            cursor.execute(
                """INSERT INTO public.idempotency_keys
                   (tenant_id, subject_id, idempotency_key, request_hash, expires_at)
                   VALUES (%s, %s, %s, %s, now() + (%s * interval '1 second'))
                   ON CONFLICT (tenant_id, subject_id, idempotency_key) DO NOTHING
                   RETURNING idempotency_key""",
                (tenant_id, subject, idempotency_key, request_hash,
                 self._idempotency_ttl_seconds),
            )
            inserted = cursor.fetchone()
            if inserted is None:
                cursor.execute(
                    """SELECT request_hash, response_status, response_body, (expires_at <= now())
                       FROM public.idempotency_keys
                       WHERE tenant_id = %s AND subject_id = %s AND idempotency_key = %s
                       FOR UPDATE""",
                    (tenant_id, subject, idempotency_key),
                )
                existing = cursor.fetchone()
                if existing is None:
                    raise RuntimeError("idempotency_record_missing_after_conflict")
                old_hash, status, body, is_expired = existing
                if is_expired:
                    cursor.execute(
                        """UPDATE public.idempotency_keys
                           SET request_hash = %s, response_status = NULL,
                               response_body = NULL,
                               expires_at = now() + (%s * interval '1 second')
                           WHERE tenant_id = %s AND subject_id = %s
                             AND idempotency_key = %s""",
                        (request_hash, self._idempotency_ttl_seconds,
                         tenant_id, subject, idempotency_key),
                    )
                elif bytes(old_hash) != request_hash:
                    raise IdempotencyConflict("idempotency_key_reused_with_different_request")
                else:
                    if status is None or body is None:
                        raise RuntimeError("idempotency_record_incomplete")
                    connection.commit()
                    return {"status": int(status), "body": body, "replayed": True}

            cursor.execute(
                """INSERT INTO public.tasks (tenant_id, owner_subject, title)
                   VALUES (%s, %s, %s)
                   RETURNING id, title, created_at""",
                (tenant_id, subject, normalized_title),
            )
            task = cursor.fetchone()
            if task is None:
                raise RuntimeError("task_insert_returned_no_row")
            task_id, saved_title, created_at = task
            body = {
                "task": {
                    "id": str(task_id),
                    "title": saved_title,
                    "created_at": created_at.isoformat()
                    if hasattr(created_at, "isoformat") else str(created_at),
                }
            }
            body_json = json.dumps(body, separators=(",", ":"))

            cursor.execute(
                """INSERT INTO public.audit_outbox
                   (tenant_id, actor_subject, action, resource_type, resource_id,
                    outcome, request_id, metadata)
                   VALUES (%s, %s, 'create_task', 'task', %s,
                           'succeeded', %s, %s::jsonb)""",
                (tenant_id, subject, str(task_id), request_id,
                 json.dumps({"idempotency_key": idempotency_key})),
            )
            cursor.execute(
                """UPDATE public.idempotency_keys
                   SET response_status = 201, response_body = %s::jsonb
                   WHERE tenant_id = %s AND subject_id = %s AND idempotency_key = %s""",
                (body_json, tenant_id, subject, idempotency_key),
            )
            connection.commit()
            return {"status": 201, "body": body, "replayed": False}
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()
