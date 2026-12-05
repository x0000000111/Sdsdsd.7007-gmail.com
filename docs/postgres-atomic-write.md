# PostgreSQL atomic task write

`src/saada/postgres.py` adds a DB-API repository method that places the task insert, idempotency response, and audit outbox insert in one PostgreSQL transaction. It sets tenant and subject context transaction-locally and rolls back the entire transaction if any statement fails.

The API resolves membership through a separate `PostgresMembershipResolver` connection identity, then supplies the returned tenant ID and verified token subject to the app-runtime repository. The API uses tenant-scoped reads and the atomic task path when the PostgreSQL repository is configured. The WSGI API now selects this path when configured with `PostgresTaskRepository`, requires an Idempotency-Key, and rejects client-supplied task IDs because PostgreSQL assigns task IDs. The SQLite fallback remains a legacy development path and must not be used as production state.

Unit tests use a fake DB-API connection to verify commit/rollback ordering. They do not substitute for live PostgreSQL integration tests, RLS tests, concurrency tests, or an audit publisher delivery test.


## Audit outbox publisher

Migration `0003_audit_outbox_delivery.sql` adds bounded delivery attempts, next-attempt scheduling, worker leases, last-error storage, and a terminal dead-letter timestamp. The dedicated `saada_audit_publisher` role receives schema usage, SELECT on the outbox, and UPDATE only on delivery-state columns. It receives no task, membership, tenant, INSERT, or DELETE privileges.

`PostgresAuditOutboxRepository` claims due rows with `FOR UPDATE SKIP LOCKED`, records a lease owner, and increments the attempt count. Acknowledgement and failure updates require the current lease owner. Failures use capped exponential backoff; exhausted events move to the dead-letter state. Expired leases can be reclaimed after a worker stops unexpectedly.

`AuditOutboxPublisher` accepts an explicit delivery callback. It has no configured network destination, credentials, scheduler, or automatic external side effect. A separately reviewed runtime must supply the callback and manage its credentials and retention. Delivery is at-least-once: the receiver should deduplicate by the stable `event_id`, because a worker may deliver successfully and crash before acknowledging.

The CI workflow starts a disposable PostgreSQL 16 service, applies all migrations to that temporary database, and runs SQL tests for membership bootstrap, active-membership RLS, publisher isolation, lease acknowledgement, and dead-letter state. These tests do not touch any user cloud database.
