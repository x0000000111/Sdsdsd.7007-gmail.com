# SAADA API integration sequencing and release gates

Status: DESIGN ONLY — no API route, database policy, migration, runtime setting, or cloud resource changed.

Branch: `saada/implementation-hardening-2026-12-03`

## Purpose

Turn the current API contract gap review into an implementation order that prevents a partially wired API from crossing the authentication, tenant-isolation, audit, or cost boundaries. This document is not authorization to deploy, provision resources, run migrations, or enable paid services.

## Non-negotiable invariants

1. Verify bearer-token signature, issuer, audience, expiry, and the configured revocation/freshness policy before using any identity claim.
2. Use only the verified immutable subject claim as the caller identity. Ignore or reject client-supplied subject, tenant, owner, and role fields.
3. Resolve exactly one active membership from an authoritative, trusted source. Zero, malformed, inactive, or ambiguous memberships fail closed.
4. Establish transaction-local tenant and subject context only after membership resolution. Every tenant-owned query must include tenant scoping and rely on enforced RLS as a second boundary.
5. Mutations, audit-outbox events, and idempotency responses must commit or roll back together.
6. Do not fall back from the cloud-native PostgreSQL path to the legacy SQLite repository.
7. Readiness must report dependency state truthfully and with bounded timeouts; liveness must not depend on PostgreSQL.
8. No deployment, cloud provisioning, IAM change, billing change, production migration, or third-party side effect is included in this work.

## Ordered implementation gates

### Gate 0 — establish the target environment (blocking)

Record and independently verify:
- PostgreSQL provider and exact server version;
- runtime database identity and migration identity, including role attributes;
- whether FORCE ROW LEVEL SECURITY is supported and how the provider applies it;
- connection-pool behavior and transaction boundaries;
- permitted zero-cost local/test environment and whether CI can run without provisioning billable resources.

Do not infer these facts from the repository or project display name. If any item is unknown, stop before membership bootstrap implementation.

### Gate 1 — close membership bootstrap design

Choose one reviewed pattern:
- a narrowly scoped database capability that resolves an exact (tenant, verified subject) pair; or
- a separately authenticated control-plane resolver.

For a database function, prove owner privileges, fixed search_path, fully qualified objects, no dynamic SQL, minimal returned fields, revoked PUBLIC execution, least-privilege EXECUTE grants, and actual FORCE RLS behavior. SECURITY DEFINER alone is not proof of an RLS bypass or safe access.

Define tenant selection before enabling multiple memberships. Until then, accept exactly one active membership and deny ambiguous results. Define how revocation races and authorization freshness are handled.

### Gate 2 — define application/repository boundaries

Use explicit protocols for:
- list tasks (tenant, subject, bounded limit, cursor);
- create task (tenant, subject, validated task fields, idempotency key);
- get task (tenant, subject, task id);
- transition task (tenant, subject, task id, target state, reason, idempotency key);
- health dependency checks.

The API layer owns HTTP parsing, request IDs, status mapping, and response serialization. The identity layer verifies tokens. The membership layer resolves authoritative access. The repository owns transaction-local context and atomic database work. No layer may accept caller-provided authorization facts.

### Gate 3 — implement contract routes only after Gates 0–2

Implement the OpenAPI contract exactly:
- GET /health/live and GET /health/ready;
- GET /v1/tasks with bounded limit and opaque next_cursor;
- POST /v1/tasks with strict request schema and required Idempotency-Key;
- POST /v1/tasks/{task_id}/transitions with strict state/reason schema and required Idempotency-Key.

Generate task UUIDs server-side. Reject unknown JSON fields where the contract says additionalProperties=false. Return the documented `items` / `item` envelopes and include request_id in error bodies. Map not-found results without revealing cross-tenant resource existence.

### Gate 4 — harden idempotency and pagination

- Verify the idempotency key length/format at the HTTP boundary.
- Keep operation identity in the fingerprint so reuse across create/transition cannot replay a different operation.
- Prove concurrent duplicate requests yield one mutation and one outbox event on real PostgreSQL.
- Treat cursors as navigation tokens, never as authorization. Explicit tenant and subject predicates remain mandatory even for valid cursors.
- Before signing cursors, define a secret-management mechanism; do not add hard-coded secrets or new paid dependencies.
- Verify timestamp serialization and cursor parsing against the actual PostgreSQL driver.

### Gate 5 — required verification

Run only in an explicitly approved, zero-cost local test environment:
- unit and HTTP contract tests;
- real PostgreSQL integration tests for transaction-local context, RLS, grants, and FORCE RLS;
- cross-tenant and cross-subject isolation tests;
- membership inactive/ambiguous/revocation tests;
- concurrent idempotency and transition tests;
- rollback tests when audit-outbox insertion fails;
- pagination boundary, malformed cursor, and concurrent-update tests;
- readiness timeout and dependency-failure tests.

Fake database tests are useful unit tests but do not satisfy the real PostgreSQL gate. Record exact commands, environment version, test counts, and results; never describe unrun tests as passing.

### Gate 6 — operational evidence (still not deployment approval)

Before any release review, provide:
- reproducible migration plan and rollback procedure;
- backup/restore drill with measured recovery evidence;
- outbox delivery retry/dead-letter behavior;
- privacy-safe logs, metrics, and alerts;
- resource limits, timeout budgets, and cost ceilings;
- security review of runtime and migration roles.

A passing technical gate does not itself authorize deployment, spending, IAM changes, or production data changes. Those require separate, specific approval.

## Current evidence and blockers

Implemented source-level building blocks on this branch include membership-result validation, transaction-local PostgreSQL context, task create/list/transition repository primitives, idempotency handling, state policy, and pure analytics. Their test files are present, but the fake-DB tests have not been executed in this workflow and are not real PostgreSQL evidence.

Still blocking API integration:
- no verified provider/version/runtime-role facts;
- no implemented and tested authoritative membership bootstrap;
- no tenant-selection flow for multiple memberships;
- legacy WSGI API still trusts the `saada_role` claim and does not use the PostgreSQL repository;
- no real PostgreSQL/RLS/concurrency test evidence;
- no proven zero-cost CI execution or operational restore evidence.

## Release decision

**NO-GO for API integration into a live service, production migration, or deployment.**

The safe next action is to gather the Gate 0 environment facts and review the membership bootstrap design against that exact environment. Until then, continue with documentation and isolated, non-deployed code review only.
