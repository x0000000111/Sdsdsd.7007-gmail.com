# Membership bootstrap and RLS implementation note

Status: implemented as a database migration on the isolated development branch; not applied to any live database.

## Change

Migration `0002_membership_bootstrap.sql` adds a narrow `SECURITY DEFINER` function, `public.resolve_active_membership`, to solve the membership/RLS bootstrap cycle. The function accepts only a tenant external key and a subject already verified by the identity layer. It returns the active membership role for that exact pair, or no row.

The function owner is a dedicated NOLOGIN, NOBYPASSRLS role. A narrowly scoped SELECT policy grants this role row visibility only so the fixed resolver functions can check the requested membership. The owner receives SELECT only on tenants and memberships. The resolver gets EXECUTE on the membership lookup function and no direct membership-table SELECT. The app runtime gets separate, narrowly scoped task/idempotency/outbox DML and EXECUTE only on the active-membership predicate; it remains NOBYPASSRLS. Both functions use a fixed pg_catalog search_path and schema-qualified table references. PUBLIC execution is revoked. Task, outbox, and idempotency RLS policies check active membership inside PostgreSQL, so revocation is enforced at statement time.

## Required runtime sequence

1. Verify token signature, issuer, audience, expiry and revocation.
2. Treat the verified token subject as the only source of subject identity.
3. Call `resolve_active_membership(tenant_external_key, verified_subject)` using the resolver identity.
4. If no row is returned, deny access.
5. Open a transaction using the separate app runtime identity.
6. Set `app.tenant_id` and `app.subject_id` with transaction-local settings, derived only from the resolver result and verified token.
7. Execute tenant-scoped operations; commit or roll back the whole unit.

Do not grant BYPASSRLS to the app runtime, resolver login, or function owner. The function-owner role must remain NOLOGIN and must not be granted to application identities.

## Verification

`tests/postgres/test_0002_membership_bootstrap.sql` checks active membership resolution for two tenants, inactive-member denial, cross-tenant read/write isolation, statement-time revocation, NOLOGIN/NOBYPASSRLS role attributes, and the resolver/runtime lack of direct table-read permission. CI runs it only against a disposable PostgreSQL 16 service using a test administrator able to SET ROLE.

## Explicit limitations

The API now supports the PostgreSQL repository path: tenant-scoped reads and task creation through the atomic task/idempotency/outbox transaction, requiring an Idempotency-Key. The legacy SQLite path remains for existing local tests and is not production-safe because its task and audit writes are separate. CI now applies migrations 0001–0003 to a disposable PostgreSQL 16 database and runs SQL privilege/RLS tests plus a two-connection concurrency test. This verifies the code and migrations in a temporary CI database; it does not certify any live database. The migration has not been run against a live database, and no cloud/IAM/secret configuration was changed.


## Four membership roles

The API policy defines:
- `reader`: read/list and inspect actions only.
- `operator`: reader actions plus task creation.
- `security_reviewer`: read/inspect plus security review; no task creation.
- `tenant_admin`: read/inspect plus task creation in the current API surface.

Membership administration, deployment, IAM, billing, destructive operations, and external writes are not exposed by this API and remain denied. A tenant-admin label does not itself grant those capabilities. Any future administrative endpoint requires its own explicit action policy, audit event, tests, and review.
