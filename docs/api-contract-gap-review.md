# SAADA API contract gap review

Status: **REVIEWED — documentation only; no runtime behavior changed**

Branch: `saada/implementation-hardening-2026-12-03`

Scope: compare `src/saada/api.py`, `tests/test_identity_api.py`, `contracts/openapi.yaml`, `src/saada/policy.py`, the PostgreSQL repository, and the current membership adapter. This review does not authorize cloud access, migration execution, deployment, billing, IAM changes, or production traffic.

## 1. Decision

**Do not connect the existing WSGI application to PostgreSQL or expose it as the cloud-native API yet.** The current application is a legacy SQLite-oriented compatibility API. The OpenAPI document describes a materially different multi-tenant service. A thin adapter around the existing routes would preserve incorrect identity, authorization, response, and audit semantics.

## 2. Confirmed contract mismatches

| Area | Current WSGI API | OpenAPI target | Required work |
|---|---|---|---|
| Health | `GET /health` only | `/health/live`, `/health/ready` | Separate process liveness from bounded dependency readiness |
| Identity | Reads `saada_role` from verified token claims | Bearer JWT plus server-side active membership | Resolve role and tenant from authoritative membership data; never trust request-supplied tenant/role |
| Tenant context | No tenant resolution or RLS transaction context | Tenant-scoped access | Resolve membership before opening tenant-scoped repository transaction |
| List tasks | Returns `{tasks: ...}`, owner-scoped SQLite repository | Returns `{items, next_cursor}`, bounded limit and cursor | PostgreSQL repository pagination exists; API adapter and real-DB cursor validation remain |
| Create task | Requires client `task_id`; accepts only title; returns `{task: ...}` | Server-generated UUID; title/description/priority; returns `{item: ...}` | Strict schema validation and generated identifiers |
| Idempotency | Not implemented in WSGI route | Required `Idempotency-Key` header | Integrate PostgreSQL reservation, fingerprint, replay, and conflict behavior |
| Transitions | No transition route | `POST /v1/tasks/{task_id}/transitions` | Pure state graph and PostgreSQL row-locked mutation/outbox/idempotency primitive now exist; API route and real-DB concurrency tests remain |
| Audit | Separate audit-log calls around repository operations | Durable mutation + audit outbox atomicity | Use one transaction; do not report success if the durable outbox write failed |
| Errors | Legacy error bodies omit required `request_id` | Contract error schema includes `error` and `request_id` | Add correlation/request ID and consistent status mapping |

## 3. Security findings

1. **Token role is not tenant membership.** The legacy route authorizes using a `saada_role` claim. The newer `ActiveMembershipResolver` validates a lookup result, but it does not implement a trusted database lookup or solve the membership-table RLS bootstrap cycle. Do not treat the adapter as a working membership backend.
2. **No tenant is selected by the API.** The PostgreSQL repository requires explicit `tenant_id` and `subject_id`; these must originate from verified identity plus authoritative membership, never request JSON or a caller-controlled header.
3. **RLS bootstrap remains unresolved.** The current membership policy itself requires tenant and subject transaction settings. Querying it through the normal tenant-scoped application role before resolving the tenant creates a circular dependency. Do not weaken the policy or grant broad table access to bypass it.
4. **Audit is not atomic in the legacy route.** The SQLite audit log and repository mutation are separate operations. The PostgreSQL repository has an atomic task/outbox creation primitive, but the WSGI route does not call it.
5. **Legacy API authorization is still incompatible.** The policy module now defines transition permission for operator and tenant_admin while keeping security_reviewer read-only, but the WSGI API still trusts the legacy `saada_role` token claim and does not resolve authoritative tenant membership. Do not connect it to the PostgreSQL repository yet.
6. **Readiness cannot claim database health yet.** There is no configured PostgreSQL readiness adapter or operational timeout policy in the current WSGI app.

## 4. Safe implementation sequence

1. Approve a membership bootstrap design: narrowly scoped resolver function or dedicated resolver role, exact ownership/grants, fixed search path if using a database function, and adversarial tests under the actual runtime role.
2. Define the complete role/action matrix, including task transitions and tenant-admin boundaries.
3. Define repository protocols for list, create, get, and transition operations; specify pagination cursor integrity and stable ordering.
4. Implement an API application against those protocols, with no SQLite fallback in the cloud-native path.
5. Bind each request to verified claims, resolved membership, and transaction-local RLS context; reject ambiguous membership until a secure tenant-selection flow exists.
6. Make task mutation, audit outbox, and idempotency response atomic. Keep outbox delivery asynchronous and independently retryable.
7. Add contract tests, real PostgreSQL integration tests, cross-tenant isolation tests, concurrency tests, and failure/rollback tests.
8. Add cost-bounded CI and operational evidence only after confirming the workflow cannot provision billable resources.

## 5. Required tests before integration is accepted

- Invalid signature, issuer, audience, expiry, revocation, and missing subject are denied.
- Inactive, absent, malformed, or ambiguous membership is denied.
- Client-supplied tenant, subject, owner, or role is rejected.
- Runtime DB role cannot bypass RLS, own protected tables, or read another tenant by changing request data.
- List pagination is stable, bounded, tenant-scoped, and matches the exact response schema.
- Create rejects unknown fields, requires the idempotency key, and safely replays identical requests.
- Same idempotency key with a different payload returns conflict; concurrent duplicates create one task and one outbox event.
- Valid and invalid state transitions are tested under concurrent requests.
- Task mutation and outbox event roll back together on failure.
- Health readiness uses bounded dependency checks and does not leak secrets or internal SQL errors.

## 6. Evidence and release status

- This review is based on source files fetched from the named development branch.
- No code, migration, runtime configuration, or cloud resource was changed by this review.
- The current PostgreSQL repository contains task creation, bounded keyset list pagination, and row-locked task transitions with audit outbox/idempotency primitives. These have only source-level and fake-DB test coverage; real PostgreSQL behavior is unverified.
- No real PostgreSQL integration evidence, CI run, restore drill, cloud deployment, or production readiness evidence is established here.

**Release decision remains NO-GO.** This document records the gap and safe next steps; it is not proof of implementation or test success.
