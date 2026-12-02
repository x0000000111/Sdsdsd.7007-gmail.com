# SAADA implementation hardening plan

Status: **PROPOSED — documentation only; no runtime changes in this commit**

This plan turns the verified contract/runtime gaps into an implementation sequence with explicit security boundaries. It does not authorize a deployment, cloud provisioning, billing, IAM changes, data migration, or production cutover.

## 1. Scope and release boundary

The existing SQLite/WSGI engine remains a local compatibility implementation. The cloud-native API and PostgreSQL schema are a separate target until the adapter, identity boundary, tests, and operations are implemented. Do not connect production traffic to a partially migrated runtime.

All external environments remain read-only by default. Build and test locally or in isolated ephemeral test resources. Any cloud resource creation, write access, IAM change, billing change, or production release requires separate explicit approval.

## 2. Required request lifecycle

For every authenticated API request:

1. Enforce HTTPS at the ingress and apply request-size and rate limits.
2. Verify the bearer token signature, issuer, audience, expiry, and revocation using the configured identity provider.
3. Treat the verified subject as the only source of caller identity. Ignore or reject caller-supplied subject, owner, tenant, and role fields.
4. Resolve the subject's active tenant membership using a narrowly scoped membership-bootstrap operation.
5. Start a database transaction and set tenant and subject context with transaction-local settings.
6. Execute the repository operation under a database role that does not own protected tables and does not have `BYPASSRLS`.
7. Commit the domain mutation, idempotency result, and audit outbox event atomically.
8. Return only the contract-defined response envelope; never return tokens, internal SQL details, or secret values.

If membership cannot be resolved, is inactive, or is ambiguous, deny the request. Never fall back to a tenant supplied by the client.

## 3. Membership bootstrap and row-level security

The membership lookup must avoid the circular dependency in which the membership table's RLS policy requires tenant context before the application knows the tenant.

Preferred design for review:

- Introduce a narrowly scoped database function or dedicated resolver role that can read only the membership rows needed to map a verified subject to active tenant memberships.
- Bind the function input to the verified subject from server-side code, not request JSON.
- Do not grant the runtime role general table ownership, superuser, or `BYPASSRLS`.
- Require an explicit tenant selection only when a subject legitimately has multiple active memberships; validate that selection against the resolver result.
- After resolution, set `app.tenant_id` and `app.subject_id` using `SET LOCAL` inside the same transaction that performs application reads/writes.
- Ensure missing, empty, malformed, or stale context yields no rows and no writes.
- Test direct SQL access under the actual runtime role, including attempts to set another tenant context.

The exact function ownership, grants, and RLS policies require a dedicated security review before implementation. Do not weaken RLS to make bootstrap easier.

## 4. Transactional task mutation, idempotency, and audit

A single database transaction must contain:

- Authorization against the resolved active membership and current task ownership/policy.
- Idempotency-key reservation scoped to tenant, subject, and operation.
- Request fingerprint comparison to reject reuse of a key with a different payload.
- Task creation or legal state transition.
- The durable idempotency response record.
- An append-only audit outbox event with actor, tenant, action, resource identifier, outcome, and correlation ID; exclude bearer tokens and sensitive payload values.

Use a unique constraint to arbitrate concurrent idempotency requests. A duplicate request with the same fingerprint returns the stored result; a different fingerprint returns a conflict. Define retention and cleanup without deleting audit evidence prematurely.

The outbox dispatcher runs separately from the request transaction. It claims pending events safely, delivers at least once, records attempts and next retry time, and moves exhausted events to a dead-letter state with alerting. Consumers must be idempotent. A dispatcher failure must not roll back an already committed task mutation or silently discard its event.

## 5. API contract implementation

Implement the OpenAPI contract exactly, including:

- `GET /health/live`: process liveness only; no dependency checks.
- `GET /health/ready`: bounded checks for required dependencies; return unavailable when PostgreSQL or another mandatory dependency is not ready.
- `GET /v1/tasks`: bounded page size, opaque cursor, stable ordering, tenant/subject authorization, and the `{items, next_cursor}` envelope.
- `POST /v1/tasks`: require an idempotency key; validate title, description, and priority; return the `{item}` envelope.
- `POST /v1/tasks/{task_id}/transitions`: enforce the documented state graph and authorize every transition.

Reject unknown fields where appropriate. Keep tenant, owner, subject, and role out of mutation request bodies. Document error codes and status mappings consistently.

## 6. Migration and PostgreSQL adapter

- Apply versioned migrations with checksums and an advisory lock.
- Fail closed on checksum drift or an unknown migration state.
- Use explicit transaction boundaries and parameterized SQL.
- Keep connection pool size and transaction timeouts bounded for the target runtime.
- Apply RLS context on every transaction; never rely on pooled session state.
- Verify indexes support tenant-scoped list and idempotency lookups.
- Test migration from an empty database and upgrade from every supported prior schema.
- Keep the SQLite adapter out of the production request path; do not silently fall back to SQLite when PostgreSQL is unavailable.

## 7. Verification matrix

| Area | Minimum evidence before release |
|---|---|
| Contract | OpenAPI validation plus route, status, schema, and response-envelope tests |
| Identity | Invalid signature, wrong issuer/audience, expired/revoked token, missing subject, inactive membership |
| Tenant isolation | Cross-tenant and cross-subject reads/writes denied; absent and forged context denied |
| Roles | Reader/operator/admin boundaries tested against the approved policy matrix |
| Idempotency | Same-key replay, changed-payload conflict, concurrent duplicate requests |
| State transitions | Valid/invalid transitions and concurrent transition races |
| Audit | Mutation/outbox atomicity, no token leakage, retry, dead-letter, and duplicate delivery |
| Database | Empty install, upgrade, checksum drift, transaction rollback, pool context isolation |
| Operations | Readiness/liveness, bounded timeouts, metrics, structured redacted logs, alert tests |
| Recovery | Isolated restore, integrity checks, row counts/checksums, measured RPO/RTO, rollback rehearsal |
| Supply chain | Dependency audit, secret scan, pinned CI actions, least-privilege workflow permissions |

## 8. Delivery sequence

1. Finalize and security-review membership bootstrap and the role/policy matrix.
2. Implement PostgreSQL migrations and repository transaction primitives.
3. Implement identity-to-membership resolution and transaction-local RLS context.
4. Implement task endpoints, idempotency, and transactional audit outbox.
5. Add contract, integration, concurrency, and adversarial isolation tests.
6. Add CI gates and isolated restore evidence.
7. Prepare infrastructure definitions and cost estimates without applying them.
8. Conduct staging verification only after separate approval for the required resources.
9. Obtain explicit owner approval for the exact release commit, target, cost, data migration, and rollback plan.

## 9. Current release decision

**NO-GO for production.** This document is a proposed implementation plan, not evidence that any item above is implemented or tested. A successful package build or local SQLite test does not establish PostgreSQL correctness, cloud identity connectivity, tenant isolation, operational readiness, or recoverability.
