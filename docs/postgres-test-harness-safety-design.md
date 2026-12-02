# SAADA PostgreSQL test harness and execution safety design

Status: DESIGN ONLY — no test runner, database driver, PostgreSQL service, container, workflow, or external resource was started.
Branch: `saada/implementation-hardening-2026-12-03`

## 1. Objective

Define a safe path from fake-DB unit tests to real PostgreSQL integration tests without risking production data or violating the zero-fee policy. This document is a design contract, not evidence that tests ran.

## 2. Test layers

### Layer A — pure unit tests
- Existing repository fake-connection tests verify SQL call order, transaction boundaries, rollback intent, input validation, and connection closure.
- Membership resolver tests verify fail-closed behavior for missing, inactive, ambiguous, malformed, and mismatched records.
- Keep these tests independent of network, credentials, cloud SDKs, and external services.

### Layer B — SQL static checks
- Parse migration files and assert expected table/index/constraint/policy statements.
- Assert RLS ENABLE and FORCE statements exist for each tenant-scoped table.
- Assert no broad grants, role creation, SUPERUSER, BYPASSRLS, SECURITY DEFINER, or public execute grants are introduced without a separately reviewed change.
- Static checks are guardrails only; they do not prove PostgreSQL semantics.

### Layer C — disposable PostgreSQL integration tests
- Run only on a local or already-approved disposable zero-cost instance matching the intended provider/version.
- Use synthetic tenant, subject, task, and audit fixtures only.
- Use distinct migration, API runtime, and publisher identities.
- Require an explicit environment opt-in and a database-name safety check; refuse known production/shared names and refuse missing safety metadata.
- Never accept a production DSN from CI or a developer shell.
- Disable outbound network access from the test process where practical.
- Apply schema to an empty disposable database, run tests, capture sanitized evidence, then drop only the explicitly created disposable database after confirming its exact name and ownership.

### Layer D — restore and recovery drill
- Restore only a known test artifact into a separate disposable target.
- Never connect the restored copy to live queues, identity providers, webhooks, email, or production database endpoints.
- Verify schema, aggregate counts, checksums, RLS, tenant isolation, audit continuity, and application compatibility.
- Measure RPO/RTO only after a complete passing drill.

## 3. Hard safety guard

The test harness must fail closed unless all of the following are true:
1. An explicit opt-in flag is set for this invocation.
2. Target environment is classified as disposable.
3. Target database name matches an allowlisted test naming convention.
4. The connection identity is not a production or shared runtime identity.
5. Provider/version and zero-cost approval are recorded.
6. No live external endpoints are configured.
7. Cleanup is scoped to the exact disposable target created by the test.

Do not implement a generic `DROP DATABASE` cleanup against an arbitrary DSN. The harness must retain the exact created database identifier and refuse cleanup if identity or ownership changed.

## 4. Required PostgreSQL scenarios

### Transaction and RLS context
- Transaction-local tenant and subject settings apply only inside the transaction.
- Settings are cleared after commit and rollback when the connection is reused.
- Missing, empty, malformed, and mismatched settings fail closed.
- A runtime role subject to FORCE RLS cannot bypass policies.
- Cross-tenant and cross-subject reads and writes are denied.

### Membership bootstrap
- Trusted identity subject resolves only active authoritative membership.
- The bootstrap path cannot enumerate tenants or accept client-selected roles.
- Zero and multiple active memberships fail closed unless a separately approved tenant-selection flow is implemented.
- Function ownership, search_path, execute grants, and definer rights are verified if a SECURITY DEFINER design is ever approved.

### Repository atomicity and concurrency
- Task create plus outbox insert commit or roll back together.
- State transition uses row locking and enforces the transition graph.
- Idempotency same-key/same-payload returns the stored response.
- Same-key/different-payload conflicts.
- Concurrent duplicate requests produce one committed mutation and one consistent replay result.
- Connection and cursor close on success and every failure path.

### Pagination
- Cursor round-trip preserves exact sort boundary.
- Invalid, tampered, malformed, and unsupported cursor versions fail safely.
- Ordering is deterministic for equal timestamps.
- Document whether concurrent updates can move rows between pages; do not imply snapshot semantics unless implemented.

### Audit outbox
- Publisher claims are concurrency-safe and bounded.
- Retries are at-least-once; consumer deduplicates by immutable event ID.
- Poison events remain retained and visible for review.
- Publisher cannot mutate tasks, memberships, or authorization data.
- API runtime cannot read or rewrite audit history beyond explicitly approved operations.

### Backup and restore
- Artifact integrity and migration compatibility are checked before restore.
- RLS and privilege checks are repeated after restore.
- Audit event identity and continuity are verified.
- No restored process can emit real external side effects.

## 5. Evidence and reporting

For each run, retain:
- commit SHA and migration checksum;
- PostgreSQL provider/version and disposable target classification;
- test command, test IDs, UTC timestamps, result counts, and sanitized failure excerpts;
- runtime/migration/worker role attributes without secret material;
- proof of outbound integrations disabled;
- cleanup result and target identifier (non-sensitive test name only).

Do not store DSNs, passwords, tokens, raw user content, or production identifiers in artifacts.

A green unit-test run must be labeled **UNIT ONLY**. A green static check must be labeled **STATIC ONLY**. Only a passing Layer C run may be called PostgreSQL integration-tested. Only a complete Layer D run may be called restore-tested.

## 6. Cost and automation controls

- Do not add a hosted CI service, paid runner, managed database, cloud container, artifact store, or telemetry sink as part of this plan.
- Do not add scheduled workflows or auto-provisioning.
- Prefer a developer-controlled local test environment after its zero-cost status is verified.
- If any dependency, image pull, storage, egress, compute, or service charge is possible, stop and request a specific cost approval.
- Do not trigger existing GitHub Actions workflows merely to test this design.

## 7. Current implementation status

- Existing fake DB unit tests are present for transaction context, repository operations, idempotency, pagination, and transitions.
- These tests have not been executed as part of this documentation change.
- No real PostgreSQL integration fixture, driver dependency, database instance, migration runner, or restore drill is established by the evidence reviewed here.
- No test has been run and no result is claimed.

## 8. Next gate

First verify the local development/test environment and exact available PostgreSQL binary/container runtime without installing software or starting a service. Then review whether a truly zero-cost, isolated local target is feasible. Only after that should an implementation change add an explicitly guarded integration harness.

**Release decision: NO-GO** until the actual provider/version, least-privilege roles, membership bootstrap, PostgreSQL integration suite, and isolated restore evidence are verified.
