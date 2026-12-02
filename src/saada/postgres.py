"""Safe PostgreSQL transaction primitives for tenant-scoped operations.

This module accepts an already-authenticated identity context. It does not
resolve JWTs, choose tenants, create connections, or provision infrastructure.
Callers must resolve active membership before entering this context manager.
"""
from contextlib import contextmanager
from uuid import UUID


def _validated_context(tenant_id, subject_id):
    try:
        normalized_tenant = str(UUID(str(tenant_id)))
    except (TypeError, ValueError, AttributeError) as exc:
        raise ValueError("invalid_tenant_id") from exc

    if not isinstance(subject_id, str):
        raise ValueError("invalid_subject_id")
    if not subject_id.strip() or len(subject_id) > 256:
        raise ValueError("invalid_subject_id")
    # Subject identifiers are opaque; preserve the exact verified claim.
    return normalized_tenant, subject_id


@contextmanager
def tenant_transaction(connection, tenant_id, subject_id):
    """Run work in one transaction with transaction-local RLS context.

    The connection must be a DB-API connection whose context manager commits
    on success and rolls back on exception (as psycopg connections do).
    The caller owns the connection lifecycle. set_config(..., true) is
    transaction-local, so pooled connections do not retain tenant context.
    """
    tenant, subject = _validated_context(tenant_id, subject_id)

    with connection:
        cursor = connection.cursor()
        try:
            cursor.execute(
                "SELECT set_config('app.tenant_id', %s, true), "
                "set_config('app.subject_id', %s, true)",
                (tenant, subject),
            )
            yield cursor
        finally:
            cursor.close()
