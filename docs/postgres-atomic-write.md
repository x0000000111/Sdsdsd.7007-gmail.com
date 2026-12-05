# PostgreSQL atomic task write

`src/saada/postgres.py` adds a DB-API repository method that places the task insert, idempotency response, and audit outbox insert in one PostgreSQL transaction. It sets tenant and subject context transaction-locally and rolls back the entire transaction if any statement fails.

The caller must supply the tenant ID from `resolve_active_membership` and the subject from a verified identity token. This class is not wired into the current WSGI API; the production API still needs to replace its SQLite repository path and require an Idempotency-Key header.

Unit tests use a fake DB-API connection to verify commit/rollback ordering. They do not substitute for live PostgreSQL integration tests, RLS tests, concurrency tests, or an audit publisher delivery test.
