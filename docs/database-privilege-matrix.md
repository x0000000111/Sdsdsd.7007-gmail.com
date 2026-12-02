# SAADA provider-neutral database privilege matrix

Status: PROPOSED — design artifact only. No roles, grants, functions, policies, or database objects were created or changed.

## Purpose

Define the separation of duties required before provider-specific SQL is written. This matrix is intentionally provider-neutral: exact role attributes and grant syntax must be validated against the selected PostgreSQL provider/version.

| Capability | Migration identity | API runtime identity | Membership resolver | Outbox publisher |
|---|---|---|---|---|
| Create/alter schema objects | Required only during reviewed migrations | Denied | Denied | Denied |
| Own protected tenant tables | Migration ownership only where provider requires it | Denied | Denied | Denied |
| BYPASSRLS | Avoid; any exception requires separate security review | Denied | Denied by default | Denied by default |
| Read/write tasks | Migration maintenance only | Tenant-scoped DML required by API | Denied | Denied |
| Read memberships | Migration maintenance only | Denied outside approved bootstrap | Exact pair lookup only | Denied |
| Change memberships | Migration maintenance only | Denied | Denied | Denied |
| Read audit outbox | Migration maintenance only | Tenant-scoped insert only | Denied | Narrow pending-event claim/read |
| Mark outbox delivered | Denied in ordinary migration/runtime path | Denied | Denied | Narrow update only |
| Read/write idempotency keys | Migration maintenance only | Tenant/subject-scoped operations | Denied | Denied |
| Install extensions | Only if provider permits and migration plan requires | Denied | Denied | Denied |
| Deploy or change cloud IAM/billing | Not implied by database role | Denied | Denied | Denied |

## Required boundaries

### Migration identity
- Used only by a controlled migration runner.
- Credentials are not available to the application process.
- Its DDL authority is limited to the migration lifecycle.
- Migration execution requires a separate explicit approval and rollback plan.

### API runtime identity
- Must not own protected tables and must not have BYPASSRLS.
- Receives only required DML privileges.
- All tenant operations use transaction-local context after token verification and authoritative membership resolution.
- Cannot create/alter schema, manage memberships, install extensions, or administer roles.

### Membership resolver
- Exposes only an exact (tenant selector, verified subject) membership decision.
- Cannot enumerate tenants or memberships.
- Returns only minimum fields required for authorization.
- Its owner/execution privileges and interaction with FORCE RLS must be proven on the target provider.
- No SECURITY DEFINER implementation is approved by this matrix.

### Outbox publisher
- Separate from API runtime.
- Can claim only eligible pending events and record delivery outcomes.
- Cannot read task payloads or memberships unless separately justified.
- Requires bounded retries, idempotent delivery, and a documented dead-letter/retention policy.

## Membership bootstrap acceptance tests

1. Missing tenant selector is rejected when more than one membership could exist.
2. Unknown verified subject returns no membership and reveals no other subject information.
3. Inactive membership is denied.
4. Exact active tenant/subject pair returns only tenant ID and allowed role.
5. A tenant selector for which the subject has no membership is denied.
6. Client-provided role or subject is ignored/rejected.
7. Resolver cannot list all tenants or memberships.
8. API runtime cannot query the membership table directly outside the approved resolver capability.
9. Runtime cannot bypass RLS, alter policies, or change role grants.
10. Resolver behavior under FORCE RLS is verified with the actual function owner and runtime identity.
11. Concurrent membership revocation follows the documented authorization freshness rule.
12. Resolver outage fails closed and produces a privacy-safe operational signal.

## Open design decision: tenant selection

The current resolver accepts exactly one active membership and rejects multiple active memberships. Preserve that behavior until a tenant-selection protocol is specified. If a tenant selector is later accepted in a request, treat it only as a lookup key; it is never proof of membership. The server must verify the exact selected tenant against the verified subject before establishing RLS context.

## Approval gates

This matrix does not authorize:
- role or grant DDL;
- SECURITY DEFINER functions;
- BYPASSRLS;
- policy changes;
- migration execution;
- secret creation or credential rotation;
- cloud deployment, IAM changes, or billing changes.

Provider/version and role facts must first be collected from the actual environment through read-only inspection. Any later implementation requires a separate, specific review of the exact SQL and privileges.

## Current decision

**NO-GO** for database role provisioning or membership bootstrap implementation. Continue documentation and source-level review only until Gate 0 evidence exists.
