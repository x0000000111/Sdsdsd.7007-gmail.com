# PostgreSQL atomic task write

`src/saada/postgres.py` adds a DB-API repository method that places the task insert, idempotency response, and audit outbox insert in one PostgreSQL transaction. It sets tenant and subject context transaction-locally and rolls back the entire transaction if any statement fails.

The API resolves membership through a separate `PostgresMembershipResolver` connection identity, then supplies the returned tenant ID and verified token subject to the app-runtime repository. The API uses tenant-scoped reads and the atomic task path when the PostgreSQL repository is configured. The WSGI API now selects this path when configured with `PostgresTaskRepository`, requires an Idempotency-Key, and rejects client-supplied task IDs because PostgreSQL assigns task IDs. The SQLite fallback remains a legacy development path and must not be used as production state.

Unit tests use a fake DB-API connection to verify commit/rollback ordering and confirm that idempotency-key values are not copied into audit metadata. Disposable PostgreSQL CI tests exercise the migrations, RLS, cross-tenant isolation, revocation, publisher permissions, dead-letter state, and concurrent two-session claims. These tests do not substitute for staging validation against an explicitly approved deployment configuration.


## Audit outbox publisher

Migration `0003_audit_outbox_delivery.sql` adds bounded delivery attempts, next-attempt scheduling, worker leases, last-error storage, and a terminal dead-letter timestamp. The dedicated `saada_audit_publisher` role receives schema usage, SELECT on the outbox, and UPDATE only on delivery-state columns. It receives no task, membership, tenant, INSERT, or DELETE privileges.

`PostgresAuditOutboxRepository` claims due rows with `FOR UPDATE SKIP LOCKED`, records a lease owner, and increments the attempt count. Acknowledgement and failure updates require the current lease owner. Failures use capped exponential backoff; exhausted events move to the dead-letter state. Expired leases can be reclaimed after a worker stops unexpectedly.

`AuditOutboxPublisher` accepts an explicit delivery callback. It has no configured network destination, credentials, scheduler, or automatic external side effect. A separately reviewed runtime must supply the callback and manage its credentials and retention. Delivery is at-least-once: the receiver should deduplicate by the stable `event_id`, because a worker may deliver successfully and crash before acknowledging.

The CI workflow starts a disposable PostgreSQL 16 service, applies migrations 0001–0003, runs SQL tests for membership bootstrap, active-membership RLS, publisher isolation, lease acknowledgement, and dead-letter state, then runs a Python integration test with two independent PostgreSQL connections to prove disjoint worker claims. The receiver callback remains explicit and at-least-once; downstream consumers must deduplicate by event_id. These tests do not touch any user cloud database.


## Privacy and delivery guarantees

Audit metadata records only that idempotency was used; it does not persist the caller's idempotency-key value. The outbox payload still contains actor subject, tenant, action, resource, request ID, and caller-supplied metadata fields defined by the schema. Production deployments must define retention, access, redaction, and export controls before enabling an external sink.

The publisher is deliberately not scheduled and has no configured destination. Its delivery guarantee is at-least-once, not exactly-once. A crash after a receiver accepts an event but before the publisher acknowledges it can cause a retry. The receiver must idempotently deduplicate on event_id.
