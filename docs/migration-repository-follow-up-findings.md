# SAADA migration and repository follow-up findings

Status: STATIC REVIEW ONLY — no SQL or Python was executed; no source, migration, database, role, or cloud resource was changed.
Branch: `saada/implementation-hardening-2026-12-03`

## Scope

Reviewed the complete `database/migrations/0001_initial.sql`, `src/saada/postgres.py`, `src/saada/postgres_repository.py`, and the existing fake-DB test modules for transaction, repository creation, and idempotency.

## Findings requiring resolution before a real database test

### 1. No explicit grants or role creation in the baseline migration

The migration creates tables and policies but does not create runtime/migration identities or issue explicit grants. The comment that production roles must not own the tables is guidance, not an enforceable setup. A deployment must not infer that a safe runtime role exists.

**Required:** provider-specific role/grant plan; prove runtime is not owner, superuser, or BYPASSRLS; grant only required operations; separately define any outbox publisher permissions.

### 2. Tenant bootstrap remains unresolved

The membership table is FORCE-RLS protected by a policy that requires tenant and subject settings. This cannot independently discover the tenant before a trusted tenant selector and bootstrap proof exist.

**Required:** implement only after provider/version and role behavior are verified, then test exact function or control-plane privileges. Do not add a broad membership bypass.

### 3. Audit outbox access needs a separate consumer boundary

The outbox RLS policy scopes by tenant only. If the runtime identity is granted SELECT on this table, any subject with tenant context could potentially read other subjects' audit events within that tenant. The migration itself does not define grants, so the actual exposure depends on future grants.

**Required:** do not grant general outbox SELECT to the task API runtime. Define a narrowly scoped publisher/consumer identity and access pattern, then test tenant and actor boundaries. Any SECURITY DEFINER or privileged consumer path requires separate review.

### 4. Tenant and membership administrative surfaces are not fully specified

The `tenants` table has no RLS policy in this migration. `tenant_memberships` has owner/member rows scoped to the current subject. Neither table definition establishes a safe tenant provisioning or membership administration workflow.

**Required:** explicitly define which trusted control-plane identity can create tenants and manage memberships; keep those operations out of ordinary task API roles. Review whether tenant metadata needs RLS or no runtime grant at all.

### 5. Idempotency expiry is recorded but not enforced

Repository code inserts a 24-hour `expires_at`, but replay logic does not check expiry and the migration provides no cleanup mechanism. Expired keys therefore remain reserved and can continue replaying/conflicting indefinitely.

**Required:** choose and document retention semantics. If keys become reusable after expiry, implement a concurrency-safe expiry/cleanup strategy and test races. Until then, describe expiry as metadata only and do not promise automatic key reuse.

### 6. Replay response status is not consistently consumed

The schema stores `response_status` and `response_body`, but replay queries read only `request_hash` and `response_body`. The create path stores 201 and transition stores 200. The future API adapter must preserve the original status and response envelope; current repository replay alone does not return the stored status.

**Required:** define a stable repository result shape containing status and body before API integration, with compatibility tests for first response and replay.

### 7. Cursor is opaque but unsigned

The pagination cursor is base64-encoded JSON, not authenticated. Explicit tenant/owner predicates still constrain the query, so it is not an authorization credential; however, callers can modify navigation boundaries and produce confusing or expensive page behavior.

**Required:** enforce strict decoding, canonical timestamp handling, bounded length, and malformed-input tests. Consider an HMAC only after a zero-cost, approved secret-management mechanism is known. Never treat the cursor as proof of access.

### 8. Fake DB tests do not establish PostgreSQL semantics

The existing fakes assert SQL fragments and transaction control flow, but cannot validate PostgreSQL RLS, role bypass, ON CONFLICT blocking, row-lock behavior, transaction isolation, driver row shapes, JSONB adaptation, or connection-pool behavior.

**Required:** add real PostgreSQL integration tests in an isolated disposable environment only after the provider/version and a genuinely zero-cost test path are confirmed. No shared or production database.

## Recommended order

1. Confirm provider, version, supported extensions, pooling mode, and exact runtime/migration roles.
2. Approve a least-privilege matrix and the outbox consumer boundary.
3. Resolve tenant provisioning and membership bootstrap.
4. Specify idempotency retention and replay result semantics.
5. Harden cursor validation and define pagination consistency.
6. Run real PostgreSQL RLS, role, transaction, concurrency, and restore tests in an isolated zero-cost environment.
7. Only then implement and contract-test the API adapter.

## Explicitly not done

No live database was contacted. No SQL was applied. No grants, roles, policies, functions, or secrets were created or changed. No tests, migrations, CI workflows, deployments, or paid resources were run.

**Release decision remains NO-GO.**
