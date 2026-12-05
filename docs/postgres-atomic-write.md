# PostgreSQL atomic task write

`src/saada/postgres.py` adds a DB-API repository method that places the task insert, idempotency response, and audit outbox insert in one PostgreSQL transaction. It sets tenant and subject context transaction-locally and rolls back the entire transaction if any statement fails.

The API resolves membership through a separate `PostgresMembershipResolver` connection identity, then supplies the returned tenant ID and verified token subject to the app-runtime repository. The API uses tenant-scoped reads and the atomic task path when the PostgreSQL repository is configured. The WSGI API now selects this path when configured with `PostgresTaskRepository`, requires an Idempotency-Key, and rejects client-supplied task IDs because PostgreSQL assigns task IDs. The SQLite fallback remains a legacy development path and must not be used as production state.

Unit tests use a fake DB-API connection to verify commit/rollback ordering. They do not substitute for live PostgreSQL integration tests, RLS tests, concurrency tests, or an audit publisher delivery test.
