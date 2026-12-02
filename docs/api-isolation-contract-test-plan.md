# SAADA API isolation, contract, and concurrency test plan

Status: TEST DESIGN ONLY — no tests were executed, no runtime code or database was changed.
Branch: `saada/implementation-hardening-2026-12-03`

## Current implementation facts

Reviewed on this branch:
- `src/saada/api.py` verifies a bearer token through an injected verifier and checks the Firebase-style issuer, audience, and non-empty subject.
- The API still trusts the `saada_role` claim from the verified token. It does not call `ActiveMembershipResolver`, does not select a tenant, and does not use the PostgreSQL repository.
- The current API GET response is `{ "tasks": ... }`; the OpenAPI contract specifies `{ "items": ..., "next_cursor": ... }`.
- The current API only exposes `GET/POST /v1/tasks`; the contract additionally describes liveness, readiness, pagination, idempotent create, and task transition routes.
- Existing `tests/test_identity_api.py` uses in-memory storage and a fake token verifier. It does not prove real JWT verification, tenant isolation, PostgreSQL RLS, or concurrency behavior.
- `ActiveMembershipResolver` is a pure adapter around a trusted lookup callable. It is not wired to the API or to a database-backed membership store.

## Release-blocking integration gaps

1. **Authorization source:** replace role-claim authorization with a trusted, authoritative active-membership lookup based on the verified subject. Never accept tenant ID or role from request headers/body.
2. **Tenant selection:** the current resolver accepts exactly one active membership. If users can belong to multiple tenants, design an authenticated tenant-selection flow before wiring it; do not silently choose the first record.
3. **Transaction context:** after membership resolution, establish tenant and subject transaction-local context on the same database connection used for each repository operation.
4. **API contract:** align routes, response envelopes, error codes, pagination, idempotency header, and transition behavior with `contracts/openapi.yaml`.
5. **Atomic audit:** ensure task mutation, audit outbox event, and idempotency response commit or roll back together. Avoid post-commit audit calls that can return an error after a successful mutation.
6. **Database evidence:** run integration tests against the selected PostgreSQL provider/version with the real migration and least-privilege runtime role. Fake connections are not evidence of RLS enforcement.

## Required test matrix

| Area | Test cases | Required result |
|---|---|---|
| Identity | missing bearer, malformed token, wrong issuer/audience, expired/revoked token, empty subject | deny; no repository call |
| Membership | no active membership, inactive membership, wrong subject, malformed tenant UUID, invalid role, lookup outage | fail closed; no tenant data returned |
| Tenant selection | exactly one active membership; multiple active memberships | accept only the unambiguous case until an authenticated selector exists |
| Request trust | tenant ID or role supplied in body/header; forged role claim | ignore/reject untrusted values; authorization comes from trusted membership data |
| RLS isolation | tenant A reads/updates tenant B task; owner A accesses owner B row | no cross-tenant or cross-owner disclosure or mutation |
| Runtime role | runtime role attempts DDL, role changes, membership writes, or RLS bypass | database rejects all prohibited operations |
| Create | valid create, invalid body, oversized body, missing idempotency key | contract-conformant response; invalid requests cause no write |
| Idempotency | same key/same payload; same key/different payload; simultaneous same-key requests | one logical mutation; replay or conflict deterministically |
| Transition | valid/invalid/terminal transition; two concurrent transitions | row-locked state validation; one valid outcome; atomic audit |
| Pagination | first page, next page, malformed cursor, cross-tenant cursor reuse, concurrent updates | bounded page; tenant predicates always applied; documented consistency semantics |
| Audit outbox | audit insert failure; transaction rollback; duplicate delivery | mutation and outbox atomic; consumer idempotent |
| Health | liveness independent of dependencies; readiness with database/audit dependency down | live remains process-only; ready reports unavailable without leaking internals |

## Test layers and evidence

### Layer A — deterministic unit tests
Test pure policy, membership-result validation, state transition rules, cursor parsing, request validation, and response serialization. These tests must not require network access or cloud credentials.

### Layer B — API contract tests
Exercise the WSGI application with injected fakes. Assert exact paths, methods, status codes, response envelopes, security headers, no-store behavior, and that unauthorized requests never call repositories.

### Layer C — PostgreSQL integration tests
Only after provider and version are explicitly identified, apply migrations to an isolated disposable test database. Use separate migration and runtime identities. Verify RLS with at least two tenants and multiple subjects. Do not run against shared or production data.

### Layer D — concurrency and recovery
Use controlled concurrent transactions for idempotency and state transitions. Test rollback after audit failure. Perform backup/restore drills only in a disposable environment with an approved zero-cost method and documented data-handling boundaries.

## Acceptance gates

- All unit and API contract tests pass.
- Real PostgreSQL tests prove tenant isolation under the actual runtime role.
- Runtime role has no superuser, BYPASSRLS, DDL, IAM, billing, or membership-administration capability.
- Audit outbox and idempotency are transactionally consistent under concurrency.
- OpenAPI contract tests pass against the implemented API.
- Restore drill is documented and verified in an isolated environment.
- Cost is demonstrably zero before any environment is created or test is run.

## Explicitly not done

No test suite was run; no PostgreSQL instance was contacted; no migrations, cloud resources, IAM changes, deployments, CI workflows, or billing actions were performed. This document is a test plan, not test evidence or release approval.

**Release decision remains NO-GO** until every applicable acceptance gate has objective evidence.
