# SAADA database migration preflight and acceptance matrix

Status: SPECIFICATION ONLY — static source review; no SQL was executed and no database, role, grant, policy, or cloud resource was changed.
Branch: `saada/implementation-hardening-2026-12-03`

## 1. Purpose and stop condition

This checklist converts the baseline migration review into a repeatable Gate 0 / Gate 1 acceptance process. It is not permission to connect to or modify any database. Do not run catalog queries against production unless separately authorized for that exact read-only inspection. All write tests belong only in an approved disposable zero-cost PostgreSQL instance.

**Current decision: NO-GO.** Provider/version, role provisioning, extension support, migration runner behavior, and membership bootstrap remain unverified.

## 2. Gate 0 — collect environment facts (read-only)

Record evidence for:
- PostgreSQL provider and exact server version.
- Database name/environment classification without exposing credentials.
- Driver, pooler, transaction mode, isolation level, connection lifetime, and statement timeout.
- Available extensions and whether `pgcrypto` is permitted.
- Migration identity, runtime identity, and any worker identity.
- Table ownership, role attributes, grants, default privileges, and whether runtime has SUPERUSER or BYPASSRLS.
- Backup/restore capability and documented zero-cost test path.

Do not retrieve or print passwords, connection strings, tokens, private keys, or secret values. If any required fact is unavailable, stop and retain NO-GO.

## 3. Static migration inventory

The current baseline migration contains:
- Tables: tenants, tenant_memberships, tasks, audit_outbox, idempotency_keys.
- RLS enabled and FORCE RLS statements for the four tenant-scoped tables.
- Policies for tenant membership, owner-scoped tasks, tenant-scoped audit outbox, and subject-scoped idempotency.
- `pgcrypto` extension prerequisite and `gen_random_uuid()` defaults.
- No role creation, grants, migration ledger, migration lock, rollback strategy, membership bootstrap function, or outbox publisher implementation.

Static review concerns:
1. Membership bootstrap is circular under the ordinary subject-and-tenant-scoped policy.
2. Policy creation is not rerun-safe; migration runner must guarantee one-time ordered execution and record immutable versions.
3. Runtime and worker grants are not defined; do not infer them from comments.
4. The outbox schema alone does not implement safe claiming, retry, poison-event retention, or a publisher.
5. Idempotency cleanup and expiry semantics need an explicit tenant-safe retention policy.
6. Provider support for `pgcrypto` and role/function capabilities is unknown.

## 4. Catalog acceptance checks (read-only)

After Gate 0 approval, collect catalog evidence in the disposable target for:
- `server_version` and installed extension versions.
- Expected tables, indexes, constraints, and migration ledger.
- `relrowsecurity` and `relforcerowsecurity` for every tenant-scoped table.
- Table owners and role flags, especially SUPERUSER and BYPASSRLS.
- Effective table, sequence, schema, and function privileges for each runtime identity.
- Policy expressions and command coverage.
- Default privileges that could silently grant future access.

Catalog output must be sanitized before attaching to the repository. Never include role passwords, connection strings, or unrelated tenant data.

## 5. Disposable-database acceptance matrix

| Area | Positive test | Negative test / invariant |
|---|---|---|
| Migration runner | Fresh install records immutable version | Duplicate/concurrent apply cannot corrupt schema |
| Extension | Required extension/version is present | Missing privilege fails clearly; no unsafe fallback |
| RLS | Correct tenant context sees authorized fixture | Missing/malformed context and foreign tenant see no data |
| FORCE RLS | Runtime obeys policies | Owner-like bypass is absent from runtime |
| Membership bootstrap | Trusted verified subject resolves exact active membership | Cannot enumerate tenants or accept client-supplied role |
| Task ownership | Owner accesses own fixture | Different subject cannot read or mutate it |
| Idempotency | Same key/hash returns stable response | Same key/different hash conflicts; concurrent duplicate is serialized |
| Audit outbox | Authorized worker claims permitted event | API runtime cannot read/alter unrelated audit history |
| Transactions | Task and outbox commit atomically | Forced outbox failure rolls back task mutation |
| Pooling | Transaction-local settings clear after completion | Context cannot leak to next pooled request |
| Retention | Expiry cleanup removes only eligible scoped rows | Active keys and audit evidence are not removed early |
| Restore | Isolated restore passes schema and data checks | No network path to production or live external sinks |

Fake database tests are useful unit tests but do not satisfy this matrix.

## 6. Membership bootstrap design gate

Do not implement a SECURITY DEFINER function until provider/version and privilege semantics are verified and independently reviewed. Any accepted bootstrap mechanism must:
- accept only the verified subject from the trusted identity verifier;
- return only the exact active membership needed for the request;
- avoid tenant enumeration and caller-controlled tenant/role assertions;
- use a narrowly scoped owner and fixed safe search_path if SECURITY DEFINER is selected;
- expose no general membership CRUD;
- have explicit grants to only the intended application capability;
- have negative tests for forged subject, inactive membership, ambiguous membership, cross-tenant probing, and privilege escalation.

If tenant selection is needed for users with multiple active memberships, define a separately authorized selection flow; never choose an arbitrary membership.

## 7. Evidence record template

For each test, retain:
- test ID and requirement;
- repository commit and migration checksum;
- disposable environment/provider/version;
- identity/role class (not secret material);
- command or test name;
- UTC start/end timestamps;
- expected and actual outcome;
- sanitized evidence reference;
- cleanup result and confirmation that no external service was contacted.

A test is not complete without evidence. Do not mark a gate complete based only on a plan, fake database, or successful commit.

## 8. Execution order

1. Read-only Gate 0 metadata review.
2. Review and approve the exact disposable zero-cost test target.
3. Resolve membership bootstrap architecture.
4. Implement migration ledger/locking and provider-specific least-privilege grants on a separate reviewed change.
5. Run migration and acceptance matrix against synthetic fixtures only.
6. Run isolated backup/restore drill and record measured RPO/RTO.
7. Update authoritative production gates only with retained evidence.

No API integration, production data access, migration execution, cloud provisioning, paid monitoring, or deployment is authorized by this document.

## 9. Release decision

**NO-GO** remains in force until all required tests pass on the actual intended provider/version, runtime privileges and RLS are independently verified, membership bootstrap is secure, and isolated recovery evidence is retained.
