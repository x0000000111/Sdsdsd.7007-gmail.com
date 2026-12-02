# SAADA baseline database migration security review

Status: REVIEW ONLY — no migration was executed and no database, role, grant, policy, or cloud resource was changed.

Branch: `saada/implementation-hardening-2026-12-03`
Reviewed source: `database/migrations/0001_initial.sql`, `src/saada/postgres.py`, `src/saada/membership.py`, and `src/saada/postgres_repository.py`.

## Executive decision

**NO-GO for applying this migration to a shared, staging, or production database.** The SQL is a useful schema baseline, but it is not yet a complete least-privilege deployment package. The actual provider/version, role model, grants, extension availability, and membership bootstrap path remain unverified.

## Confirmed observations

### 1. Membership bootstrap is structurally unresolved

The `tenant_memberships` policy requires both transaction settings:
- `app.tenant_id` must match the row tenant;
- `app.subject_id` must match the row subject.

The application cannot discover the tenant from this table using the ordinary tenant-scoped runtime role before it has a tenant context. The current `ActiveMembershipResolver` validates the result of a trusted lookup but does not implement that lookup. Do not weaken the policy or accept a tenant/role from request input to break this cycle.

### 2. Role and grant provisioning is absent

The migration ends with comments describing the desired runtime/migration separation, but does not create roles or grant privileges. This is safer than guessing provider-specific role capabilities, but means the migration alone does not produce a runnable least-privilege deployment.

Before writing role SQL, establish:
- provider and exact PostgreSQL version;
- whether managed service roles support the required ownership and function behavior;
- migration identity and runtime identity;
- exact DML/sequence/function privileges required by the repository;
- proof that runtime is neither table owner nor BYPASSRLS.

Do not add broad grants, table ownership, or BYPASSRLS as a shortcut.

### 3. Extension prerequisite must be explicit

The migration requests `pgcrypto`. Confirm that the target provider/version permits this extension and that the migration identity can install it. If UUID generation is changed to a built-in alternative, review compatibility and migration behavior first; do not silently assume extension installation will succeed.

### 4. Migration rerun behavior is not fully idempotent

Tables and indexes use `IF NOT EXISTS`, but policy creation does not. A partially applied migration or rerun may fail when a policy already exists. A migration runner should track immutable migration versions and apply each migration once; if rerun safety is required, add an explicit, reviewed policy-existence strategy rather than blindly dropping/recreating policies.

### 5. Audit outbox access needs an explicit worker boundary

The outbox table is tenant-scoped by RLS, but no publisher/worker role, claim protocol, delivery retry policy, dead-letter policy, or delivery audit is implemented in this migration. A future publisher must not receive unrestricted access by default. Define whether it is a narrowly scoped worker capability or a trusted service boundary, then test its access independently from the API runtime identity.

### 6. Idempotency retention needs an operational policy

Rows expire after a repository-defined period, but the migration contains no cleanup process or retention policy. Define safe cleanup, storage bounds, and behavior for retries after expiry. Cleanup must be tenant-safe and must not create a cross-tenant access path.

### 7. RLS remains defense in depth, not the only authorization layer

The repository includes explicit tenant and owner predicates in task operations, which is desirable. The API must still verify identity, resolve membership, authorize the role/action pair, and pass only the resulting trusted tenant/subject context. A transaction-local setting is context, not proof of identity.

## Required tests before migration approval

Run only against a disposable, explicitly approved zero-cost PostgreSQL test instance of the same provider/version as the intended target:
1. Apply the migration from an empty database and record exact server version.
2. Verify every table's RLS enabled and FORCE RLS state.
3. Verify runtime role is not owner and has no BYPASSRLS.
4. Verify no tenant context returns no rows and cannot write tenant-owned rows.
5. Verify transaction-local settings disappear after commit and rollback on pooled connections.
6. Verify cross-tenant and cross-subject reads/writes are denied.
7. Verify membership bootstrap capability returns only the requested exact tenant/verified subject pair and cannot enumerate memberships.
8. Verify audit publisher access is limited to the intended claim/delivery operations.
9. Verify duplicate migration invocation behavior is controlled by the migration runner.
10. Verify extension and required grants using the actual provider-managed roles.

Fake-DB unit tests do not satisfy these database acceptance tests.

## Gate 0 environment evidence still required

No provider/version, runtime role, migration role, extension capability, or pool configuration is established by the checked-in files. Obtain these from the actual environment's read-only metadata view before implementing provider-specific SQL.

## Safe next step

Keep the API disconnected. Prepare a provider-neutral privilege matrix and membership-bootstrap acceptance-test specification. Implement no role DDL, SECURITY DEFINER function, grant, migration, or runtime connection until Gate 0 facts are verified.

## Release decision

**NO-GO** for migration execution, API integration, production data access, or deployment. This review is documentation only and does not claim that PostgreSQL tests were run.
