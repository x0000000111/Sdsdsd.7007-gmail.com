# SAADA rebuild execution plan

## Stage 0 — contract and schema (current branch)
- Canonical OpenAPI 3.1 contract at `contracts/openapi.yaml`.
- Initial PostgreSQL tenant schema, task table, idempotency ledger and transactional audit outbox at `database/migrations/0001_initial.sql`.
- Review RLS behavior with non-owner runtime roles; table owners and BYPASSRLS roles are not acceptable for application traffic.

## Stage 1 — repository and service
- Implement a PostgreSQL repository using parameterized SQL and explicit transaction boundaries.
- For each request, verify JWT first, resolve active tenant membership, then use a database transaction with `SET LOCAL app.tenant_id` and `SET LOCAL app.subject_id`.
- Insert the business mutation and its audit outbox event in the same transaction.
- Implement a durable outbox publisher with retry/backoff and a dead-letter alert path.
- Implement state-machine transition validation and idempotency conflict detection.
- Add integration tests using a real PostgreSQL service in CI; SQLite tests are not a substitute for RLS tests.

## Stage 2 — application and dashboard
- Implement the exact OpenAPI paths and response envelopes.
- Generate or validate the dashboard API client from the contract.
- Remove all caller-supplied owner, tenant, and role fields from write requests.
- Add pagination, request IDs, rate limiting, and structured errors.

## Stage 3 — cloud platform
- Terraform separate dev/staging/prod projects or isolated environments.
- Cloud Run, Cloud SQL, Secret Manager, private Cloud Storage, Cloud Logging/Monitoring, Cloud Tasks/Pub/Sub.
- Workload Identity Federation for CI; no service-account JSON keys.
- Least-privilege runtime and migration identities, private DB connectivity, and controlled egress.

## Stage 4 — recovery and release
- Snapshot legacy sources before migration; never overwrite source databases.
- Reconcile counts, keys, ownership, timestamps and checksums; quarantine ambiguous ownership.
- Restore backups into a separate database and run application-level verification.
- Run security, tenant isolation, load, failure injection, rollback and monitoring drills.
- Release only after explicit owner approval and documented RPO/RTO.

## Non-negotiable
No production cutover while the data inventory, tenant mapping, audit retention, restore proof, threat review, or rollback plan is incomplete.
