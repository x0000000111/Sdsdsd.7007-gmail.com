# SAADA Unified Evolution Integration Plan

Status: **ACTIVE — integration foundation only; production NO-GO**
Date: 2026-12-08
Base: `rebuild/saada-cloud-native-v1` at `a1fb272a2a28f2762ffae67ec06b2d3df5e0ae5d`

## Decision

Use the cloud-native rebuild as the target platform, while preserving and progressively integrating proven S03/S04 capabilities. This is a strangler-style migration, not a rewrite that discards existing engines. No legacy component is considered integrated until its source, license/provenance, interfaces, tests, data ownership, and failure behavior have been inspected.

## Non-negotiable operating constraints

- `mode = sandbox`
- `execution = manual_tick_only`
- `cloud_spend_usd = 0.0`
- `physical_actuation = false`
- `self_approve = false`
- `rollback = true`
- No production deployment, cloud provisioning, secret creation, destructive migration, or branch merge is authorized by this plan.
- Preserve original databases and artifacts; migrations are additive, repeatable, checksummed, and rehearsed against isolated copies.
- External AI providers are optional adapters. No provider may silently become an authority, bypass policy, or approve its own output.

## Target logical architecture

1. **Control plane / orchestrator** — task lifecycle, scheduling intents, policy evaluation, trace correlation, bounded retries. Execution remains manual-tick only until separately authorized.
2. **Capability adapters** — S03/S04 engines, analytics, profiler, manifest guard, export/bundle, sync, backup/restore, and ChatGPT/Gemini connectors behind versioned interfaces.
3. **Canonical data plane** — PostgreSQL for the cloud-native target; immutable source snapshots and explicit migration provenance. Local sandbox adapters may remain for offline tests.
4. **Trust and governance plane** — identity verification, tenant membership, deny-by-default authorization, approval separation, audit outbox, integrity checks, rollback.
5. **Quality plane** — contract, unit, property, integration, security, concurrency, recovery, and regression tests with retained evidence.
6. **Observability plane** — structured redacted logs, correlation IDs, metrics, health/readiness, audit delivery status, and evidence manifests.
7. **Presentation plane** — dashboard and reports generated from the same API contract.

## Integration inventory and acceptance gates

| Capability | Required integration contract | Acceptance evidence | Current disposition |
|---|---|---|---|
| S03/S04 engines | Versioned request/result envelope; deterministic input hash; provenance; timeout and error taxonomy | Golden fixtures, schema compatibility, replay and regression tests | Source inventory required; not yet integrated in this branch |
| Dual-engine evaluation | Independent proposals; policy-based comparison; disagreement escalation; no self-approval | Adversarial disagreement tests, provenance and approval-boundary tests | Architecture defined; implementation pending |
| SAADA sync | Idempotent cursor/checkpoint, conflict policy, bounded retry, tombstones, checksum verification | Replay, duplicate, interruption, conflict and recovery tests | Existing sync source must be located and inspected |
| Export/bundle | Manifest, canonical ordering, SHA-256 per file, safe paths, atomic output | Tamper, traversal, partial-write, reproducibility tests | Existing export source must be located and inspected |
| Manifest guard | Strict schema, allowlisted paths, size/count limits, reject symlinks/path traversal | Malformed manifest and filesystem race tests | Existing guard source must be located and inspected |
| Audit chain | Transactional outbox, stable event IDs, redaction, append-only retention | Atomicity, retry, duplicate-delivery and integrity tests | PostgreSQL publisher not implemented |
| Identity and roles | Verify issuer/audience/signature/expiry; resolve active membership through trusted bootstrap | Expiry, revocation, tenant-crossing, role and missing-context tests | Contract gap remains open |
| Database | PostgreSQL repository, migration runner, transaction-local RLS context | Real PostgreSQL CI; cross-tenant/subject isolation | Schema foundation only |
| ChatGPT/Gemini | Provider-neutral adapter; explicit consent/config; budget and timeout guards; no secrets in logs | Mock contract tests, disabled-provider tests, redaction tests | Credentials and source adapter audit required |
| Backup/restore | Immutable source snapshot, encrypted isolated restore, reconciliation | Restore drill with counts/checksums and rollback proof | Existing local primitives do not prove cloud recovery |
| Dashboard/API | Generated/validated client from canonical OpenAPI | Contract tests and authenticated end-to-end tests | Existing API mismatch documented in rebuild gap register |

## Delivery sequence

### Gate 0 — source preservation and inventory
- Enumerate every available repository, branch, PR, artifact, database, and source bundle for S03/S04.
- Record immutable source commit IDs and SHA-256 manifests.
- Classify each component as retain, adapt, replace, duplicate, or retire; retirement requires explicit evidence and owner approval.
- Do not copy unknown binaries or secrets into Git.

### Gate 1 — interface and trust contracts
- Define canonical envelope: schema version, event ID, correlation ID, causation ID, UTC timestamp, producer, tenant/subject derived from verified context, payload, provenance, and integrity metadata.
- Define adapter interfaces and compatibility policy.
- Define explicit state machine and authorization matrix.
- Resolve the membership-bootstrap/RLS circularity with a narrowly scoped, reviewed trusted lookup path.

### Gate 2 — vertical slices
Implement and test one end-to-end capability at a time in sandbox: input validation -> adapter -> policy -> persistence -> audit -> export/report. Start with sync and bundle integrity because they protect migration evidence.

### Gate 3 — data and API
- Implement PostgreSQL repository and migration runner.
- Couple task mutation, idempotency result, and audit outbox event in one transaction.
- Generate or validate dashboard client against OpenAPI.
- Keep tenant and owner fields out of client-controlled write payloads.

### Gate 4 — provider integrations
- Make ChatGPT/Gemini optional, replaceable providers behind a common adapter.
- Require explicit configuration and user-controlled credentials.
- Enforce zero-spend mode by refusing network calls that could incur charges.
- Store no credentials in source, artifacts, prompts, logs, or test fixtures.

### Gate 5 — verification
- Run unit and schema tests on every adapter.
- Run real PostgreSQL integration tests for RLS, transaction rollback, idempotency and concurrent transitions.
- Run sync replay, archive tamper, backup restore, path traversal, dependency and secret scans.
- Produce machine-readable evidence with commit SHA, environment, command, UTC timestamp, result and artifact hashes.
- A passing historical CI run is not evidence for a new commit.

### Gate 6 — release review
- Staging only after credentials, infrastructure, security review and owner authorization are available.
- Production remains NO-GO until every item in `docs/production-release-gates.md` has retained evidence and the owner approves the exact commit and rollback plan.

## Immediate blockers

1. The S03/S04 source inventory is not present in the inspected main-branch tree; prior conversation descriptions are not source code or test evidence.
2. The cloud-native PR explicitly documents missing PostgreSQL runtime, membership integration, audit publisher, contract implementation and recovery evidence.
3. No live cloud environment, credentials, project/region approval, or staging restore target was verified.
4. This connector session can create GitHub branches/files/PRs and inspect GitHub evidence, but it has not executed the repository's Python test suite locally.

## Definition of done

A capability is done only when source is present, interface and threat boundaries are documented, tests pass on the exact commit, evidence is retained, rollback is demonstrated where stateful, and no operating constraint is violated. A plan, PR, schema, or green historical CI badge alone is not completion.
