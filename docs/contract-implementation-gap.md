# Contract-to-runtime gap register

Status: **OPEN — production release blocked**.

This register compares the cloud-native contract with the runtime currently present on this branch. It is deliberately conservative: a schema or design document is not counted as an implemented feature.

## Verified gaps

| Area | Contract / target | Current runtime evidence | Required work |
|---|---|---|---|
| Health | `GET /health/live` and `GET /health/ready` | Existing WSGI API exposes only `GET /health` | Implement separate liveness and dependency-aware readiness endpoints. |
| Task list | `{items, next_cursor}`, limit and cursor | Existing API returns `{tasks}`; no pagination contract | Implement cursor pagination and the exact response envelope. |
| Task create | Idempotency-Key; title, description, priority; `{item}` | Existing API requires caller task_id and returns `{task}`; no idempotency-key handling | Implement transactionally persisted idempotency and contract validation. |
| State transitions | `POST /v1/tasks/{task_id}/transitions` | No transition route in existing API | Implement legal transition graph, tenant/owner authorization, audit and idempotency in one transaction. |
| Persistence | PostgreSQL, tenant-scoped repository, RLS | Existing application is built around its pre-existing repository interface; PostgreSQL adapter is not present in this branch | Implement and integration-test a PostgreSQL repository; remove SQLite from production request path. |
| Membership bootstrap | Resolve tenant membership before setting tenant RLS context | Membership policy itself requires tenant context, so naïve lookup is circular | Design and security-review a narrowly scoped trusted membership-resolution path before app access. |
| Audit | Transactional audit outbox in same transaction as state changes | Existing API uses an injected local audit logger; no PostgreSQL outbox writer/dispatcher | Persist outbox records in the same DB transaction and deliver with retry/dead-letter handling. |
| Identity | Verified identity plus active tenant membership and role | Existing verifier checks Firebase-style issuer/audience and a role claim; no tenant-membership authorization integration | Resolve active membership from trusted identity subject and enforce DB-backed role on every operation. |
| Runtime operations | Durable workers, monitoring, secret management, managed backups and tested restore | Not implemented or provisioned by the SQL/API contract files | Complete the production release gates and verify each in the target cloud project. |

## Important security and consistency constraints

1. Never trust tenant IDs, owner IDs, roles, or identity claims supplied in request JSON.
2. Verify the token first, then resolve active membership through a trusted bootstrap path. Do not set `app.tenant_id` from an untrusted client value.
3. Set `app.tenant_id` and `app.subject_id` transaction-locally on every database transaction. The runtime DB role must not own protected tables and must not have `BYPASSRLS`.
4. The current task RLS policy is owner-only. Tenant administrators do not automatically gain visibility into other owners' tasks; any broader access must be an explicit, tested policy change.
5. Task mutation, idempotency result, and audit outbox event must commit or roll back together.
6. Readiness must fail when required dependencies are unavailable; liveness must not depend on PostgreSQL.
7. Do not route production traffic to the existing SQLite implementation on a multi-instance Cloud Run service.

## Acceptance evidence required

- Contract tests prove exact paths, methods, status codes, schemas and response envelopes.
- PostgreSQL integration tests run migrations from an empty database and test cross-tenant and cross-subject isolation, missing context, membership revocation, and role boundaries.
- Concurrency tests prove idempotency and legal task transitions under simultaneous requests.
- Audit tests prove mutation and outbox atomicity, dispatcher retries, and no secret/token leakage.
- A staging restore drill proves point-in-time recovery into an isolated target and validates row counts/checksums before cutover.
- CI passes on the final commit; staging smoke, security and load tests are recorded.
- Owner approves the exact release commit and rollback plan.

No production deployment is authorized by this document. The system remains **NO-GO** until every acceptance item and the production release gates are evidenced.
