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
                 json.dumps({"idempotency_used": True})),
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


    def append_audit_event(
        self, *, tenant_id, actor_subject, action, outcome, request_id,
        resource_type="api_request", resource_id=None, metadata=None
    ):
        """Append a non-mutating API audit event through the transactional outbox."""
        if not isinstance(actor_subject, str) or not actor_subject.strip() or len(actor_subject) > 256:
            raise ValueError("invalid_audit_actor")
        if not isinstance(action, str) or not 1 <= len(action) <= 128:
            raise ValueError("invalid_audit_action")
        if outcome not in {"authorized", "denied", "succeeded", "failed"}:
            raise ValueError("invalid_audit_outcome")
        if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 256:
            raise ValueError("invalid_audit_request_id")
        if not isinstance(resource_type, str) or not 1 <= len(resource_type) <= 128:
            raise ValueError("invalid_audit_resource_type")
        if resource_id is not None and (
            not isinstance(resource_id, str) or len(resource_id) > 256
        ):
            raise ValueError("invalid_audit_resource_id")
        safe_metadata = metadata if isinstance(metadata, dict) else {}
        metadata_json = json.dumps(safe_metadata, sort_keys=True, separators=(",", ":"))
        connection = self._connection_factory()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute("BEGIN")
            cursor.execute(
                "SELECT set_config('app.tenant_id', %s, true), "
                "set_config('app.subject_id', %s, true)",
                (str(tenant_id), actor_subject.strip()),
            )
            cursor.execute(
                """INSERT INTO public.audit_outbox
                   (tenant_id, actor_subject, action, resource_type, resource_id,
                    outcome, request_id, metadata)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)""",
                (tenant_id, actor_subject.strip(), action, resource_type,
                 resource_id, outcome, request_id.strip(), metadata_json),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()


class AuditOutboxLeaseLost(RuntimeError):
    """The worker no longer owns the event lease."""


class PostgresAuditOutboxRepository:
    """Least-privilege PostgreSQL outbox repository for a dedicated publisher role."""

    def __init__(self, connection_factory, *, max_batch_size=100):
        if not callable(connection_factory):
            raise TypeError("connection_factory_required")
        if not isinstance(max_batch_size, int) or not 1 <= max_batch_size <= 500:
            raise ValueError("invalid_max_batch_size")
        self._connection_factory = connection_factory
        self._max_batch_size = max_batch_size

    @staticmethod
    def _validate_worker(worker_id):
        if not isinstance(worker_id, str) or not worker_id.strip() or len(worker_id) > 128:
            raise ValueError("invalid_worker_id")
        return worker_id.strip()

    def claim_batch(self, worker_id, *, limit=25, lease_seconds=60):
        """Claim due events with SKIP LOCKED; stale leases can be reclaimed."""
        worker = self._validate_worker(worker_id)
        if not isinstance(limit, int) or not 1 <= limit <= self._max_batch_size:
            raise ValueError("invalid_batch_limit")
        if not isinstance(lease_seconds, int) or not 15 <= lease_seconds <= 3600:
            raise ValueError("invalid_lease_seconds")
        connection = self._connection_factory()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute("BEGIN")
            cursor.execute(
                """UPDATE public.audit_outbox
                   SET dead_lettered_at = now(), locked_at = NULL, locked_by = NULL
                   WHERE delivered_at IS NULL AND dead_lettered_at IS NULL
                     AND delivery_attempts >= max_delivery_attempts
                     AND (locked_at IS NULL OR locked_at < now() - (%s * interval '1 second'))""",
                (lease_seconds,),
            )
            cursor.execute(
                """WITH candidates AS (
                     SELECT id
                     FROM public.audit_outbox
                     WHERE delivered_at IS NULL AND dead_lettered_at IS NULL
                       AND next_attempt_at <= now()
                       AND delivery_attempts < max_delivery_attempts
                       AND (locked_at IS NULL
                            OR locked_at < now() - (%s * interval '1 second'))
                     ORDER BY next_attempt_at, occurred_at, id
                     FOR UPDATE SKIP LOCKED
                     LIMIT %s
                   )
                   UPDATE public.audit_outbox AS event
                   SET delivery_attempts = event.delivery_attempts + 1,
                       locked_at = now(), locked_by = %s
                   FROM candidates
                   WHERE event.id = candidates.id
                   RETURNING event.event_id::text, event.tenant_id::text,
                     event.actor_subject, event.action, event.resource_type,
                     event.resource_id, event.outcome, event.request_id,
                     event.metadata, event.occurred_at""",
                (lease_seconds, limit, worker),
            )
            rows = cursor.fetchall()
            connection.commit()
            keys = (
                "event_id", "tenant_id", "actor_subject", "action",
                "resource_type", "resource_id", "outcome", "request_id",
                "metadata", "occurred_at",
            )
            return [dict(zip(keys, row)) for row in rows]
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def mark_delivered(self, event_id, worker_id):
        worker = self._validate_worker(worker_id)
        connection = self._connection_factory()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                """UPDATE public.audit_outbox
                   SET delivered_at = now(), locked_at = NULL, locked_by = NULL,
                       last_error = NULL
                   WHERE event_id = %s AND locked_by = %s
                     AND delivered_at IS NULL AND dead_lettered_at IS NULL""",
                (event_id, worker),
            )
            if cursor.rowcount != 1:
                raise AuditOutboxLeaseLost("audit_outbox_lease_lost")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def mark_failed(
        self, event_id, worker_id, error, *,
        base_backoff_seconds=5, max_backoff_seconds=3600
    ):
        worker = self._validate_worker(worker_id)
        if not isinstance(error, str):
            error = type(error).__name__
        safe_error = error.replace("\x00", "")[:2000]
        if not isinstance(base_backoff_seconds, int) or not 1 <= base_backoff_seconds <= 300:
            raise ValueError("invalid_base_backoff")
        if not isinstance(max_backoff_seconds, int) or not base_backoff_seconds <= max_backoff_seconds <= 86400:
            raise ValueError("invalid_max_backoff")
        connection = self._connection_factory()
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                """UPDATE public.audit_outbox
                   SET last_error = %s,
                       next_attempt_at = now() + (
                         LEAST(%s::double precision,
                           %s::double precision * power(2::double precision,
                             GREATEST(delivery_attempts - 1, 0)))
                         * interval '1 second'),
                       dead_lettered_at = CASE
                         WHEN delivery_attempts >= max_delivery_attempts THEN now()
                         ELSE NULL END,
                       locked_at = NULL, locked_by = NULL
                   WHERE event_id = %s AND locked_by = %s
                     AND delivered_at IS NULL AND dead_lettered_at IS NULL""",
                (safe_error, max_backoff_seconds, base_backoff_seconds,
                 event_id, worker),
            )
            if cursor.rowcount != 1:
                raise AuditOutboxLeaseLost("audit_outbox_lease_lost")
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()


class AuditOutboxPublisher:
    """Dispatch claimed events through an explicitly supplied delivery callback.

    This class has no network client or destination configured by default.
    Delivery occurs only when an operator supplies a callback at runtime.
    """

    def __init__(self, repository):
        if not all(callable(getattr(repository, name, None)) for name in (
            "claim_batch", "mark_delivered", "mark_failed"
        )):
            raise TypeError("audit_outbox_repository_required")
        self._repository = repository

    def run_once(self, worker_id, deliver, *, limit=25, lease_seconds=60):
        if not callable(deliver):
            raise TypeError("delivery_callback_required")
        events = self._repository.claim_batch(
            worker_id, limit=limit, lease_seconds=lease_seconds
        )
        delivered = 0
        failed = 0
        for event in events:
            try:
                deliver(event)
            except Exception as exc:
                self._repository.mark_failed(event["event_id"], worker_id, exc)
                failed += 1
                continue
            self._repository.mark_delivered(event["event_id"], worker_id)
            delivered += 1
        return {"claimed": len(events), "delivered": delivered, "failed": failed}
