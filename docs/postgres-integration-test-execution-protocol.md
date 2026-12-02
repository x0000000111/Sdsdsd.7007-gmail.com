# SAADA PostgreSQL integration test execution protocol

Status: EXECUTION PLAN ONLY — no database was provisioned or contacted; no tests, migrations, CI jobs, or paid resources were run.
Branch: `saada/implementation-hardening-2026-12-03`

## 1. Entry conditions

Do not start integration tests until all conditions below are recorded and reviewed:

- Exact PostgreSQL provider and server version.
- Driver and version used by the application.
- Connection pooler mode (session, transaction, or direct connection) and transaction isolation level.
- Disposable, isolated database endpoint with no production or shared data.
- Written confirmation that the environment and test execution have zero monetary cost, including storage, network egress, build minutes, and idle resources.
- Separate migration-owner and non-owner runtime roles; runtime role is not superuser, table owner, or BYPASSRLS.
- A repeatable teardown procedure and evidence that teardown cannot affect another environment.
- No real user tokens, secrets, or production data in fixtures.

If any condition is unknown, stop at static review. Do not infer provider behavior from generic PostgreSQL documentation.

## 2. Test layers

### Layer A — schema and migration

- Apply the baseline migration to a newly created disposable database.
- Verify expected tables, constraints, indexes, RLS enablement, and FORCE RLS flags.
- Inspect effective privileges for every role.
- Verify extension availability and the privilege required to install/use `pgcrypto`.
- Re-run migration only if the migration system explicitly supports repeatability; do not assume `IF NOT EXISTS` makes every migration safely repeatable.
- Confirm teardown removes only the disposable database.

### Layer B — identity, membership, and RLS

Use at least two tenants and two subjects per tenant, with distinct rows and no shared identifiers.

- Missing transaction-local tenant/subject context denies access.
- Tenant A context cannot read or mutate Tenant B rows.
- Subject A cannot read or mutate Subject B tasks in the same tenant.
- Membership lookup cannot be bootstrapped by trusting request-supplied tenant IDs.
- Inactive membership is denied.
- Zero or multiple active memberships fail closed under the current resolver contract.
- A role without mutation permission cannot create or transition tasks.
- Runtime role cannot bypass RLS through ownership, superuser, role membership, or BYPASSRLS.
- Connection-pool reuse does not leak transaction-local settings between requests.

Do not add a membership bypass merely to make these tests pass. First approve a narrow, provider-verified bootstrap design.

### Layer C — repository transaction invariants

- Task creation and its audit event commit together.
- Audit insert failure rolls back task creation.
- Task transition and its audit event commit together.
- Invalid transition leaves task state unchanged.
- Row lock serializes conflicting transitions.
- Explicit tenant and owner predicates remain present even with RLS enabled.
- Every repository path closes or safely returns its connection to the pool.

### Layer D — idempotency and concurrency

Run simultaneous sessions, not sequential fake calls:

- Same key/same payload: one task, one audit event, equivalent stored result for every caller.
- Same key/different payload: one committed operation, other caller receives conflict.
- Different tenant or subject: independent key scopes.
- Create replay preserves original 201 status and response body.
- Transition replay preserves original 200 status and response body.
- Failure before commit rolls back reservation, mutation, audit, and response.
- Simulated client disconnect around commit is resolved by retrying with the same key.
- Expired-but-retained key remains reserved under the current non-reuse policy.
- Cleanup, if introduced later, cannot race with in-flight requests or permit duplicate creation.

### Layer E — pagination and data integrity

- Reject malformed, oversized, invalid-UTF8, invalid-JSON, timezone-naive, and invalid-UUID cursors.
- Cursor values never override tenant/owner authorization predicates.
- Verify ordering for identical timestamps using the UUID tie-breaker.
- Verify behavior when rows are updated between pages; document that keyset pagination is not a snapshot.
- Test actual driver timestamp and row mapping shapes.
- Test JSONB adaptation and stored-response decoding.

### Layer F — audit outbox

- Ordinary API role cannot SELECT audit events.
- API role cannot UPDATE or DELETE existing event content.
- Publisher cannot mutate tasks or memberships.
- Concurrent publishers claim distinct pending events.
- Sink retries use stable event IDs and are deduplicated by the sink.
- Delivery is not marked successful before sink acknowledgement.
- Poison events remain visible for operator review.
- Archive and restore preserve event IDs and integrity evidence.

### Layer G — backup and restore

- Create a disposable database snapshot/backup using the provider-supported method.
- Restore into a separate isolated target, never over a shared database.
- Verify schema, constraints, RLS, role grants, row counts, and representative referential integrity.
- Verify audit records and idempotency records survive according to the approved retention policy.
- Run cross-tenant and cross-subject negative access tests against the restored target.
- Record measured recovery point and recovery time; do not claim RPO/RTO targets without measured evidence.
- Destroy both test databases and backups according to the approved test teardown policy.

## 3. Evidence required per test

Each test record must include:

- Test ID and requirement reference.
- Exact server, driver, pooler, and isolation versions/settings.
- Role used and its effective privileges.
- Fixture description using synthetic identifiers only.
- Expected and observed result.
- SQLSTATE or sanitized exception class where relevant.
- Transaction outcome and row-count assertions.
- Evidence location and reviewer.
- Cleanup confirmation.

Never store credentials, bearer tokens, personal data, or full sensitive payloads in test logs.

## 4. Stop conditions

Stop immediately if:

- The endpoint is not positively identified as disposable.
- Any test could touch production/shared data.
- Costs cannot be proven zero.
- The runtime identity has unexpected owner, superuser, or BYPASSRLS privileges.
- RLS behavior differs from the reviewed policy.
- Cross-tenant or cross-subject access succeeds.
- Audit mutation is possible from the ordinary API role.
- A restore operation targets the source database.
- A test requires broad SECURITY DEFINER privileges or a blanket RLS bypass.

## 5. Exit criteria

The integration gate passes only when all required layers pass under the intended non-owner runtime role, concurrency tests are repeatable, restore evidence is recorded, and the results are reviewed. Fake DB tests remain useful unit tests but do not substitute for these results.

## Current SAADA status

No PostgreSQL provider/version or isolated zero-cost endpoint has been confirmed in this work session. Therefore none of the integration, concurrency, RLS, or restore tests has been executed. No schema or runtime changes are authorized by this document.

**Release decision: NO-GO until the entry conditions and all required test layers pass.**
