# SAADA threat model and security acceptance gates

Status: engineering threat-model baseline for review. This document does not certify the system, replace an independent penetration test, or authorize deployment.

## 1. Scope and trust boundaries

In scope:
- Human clients and the API boundary.
- Verified identity tokens and active tenant membership.
- PostgreSQL tenant data, RLS, idempotency records, and audit outbox.
- Separate migration, membership-resolver, app-runtime, and audit-publisher database identities.
- CI workflows and repository changes.
- Optional external identity and audit destinations, which remain unconfigured by default.

Out of scope until separately designed: production cloud networking, real tenant onboarding, real secrets management, external event delivery, mobile-device management, and production data migration.

Trust boundaries:
1. Client to API: all client input is untrusted.
2. Identity provider to API: token claims are trusted only after cryptographic verification, issuer/audience/expiry/revocation checks.
3. API to membership resolver: tenant and subject are derived from verified identity and trusted server configuration.
4. Runtime to PostgreSQL: use distinct least-privilege identities; RLS is enforced under non-owner roles without BYPASSRLS.
5. Outbox publisher to destination: external writes are disabled until a destination and data-sharing approval are explicitly configured.
6. CI to repository: workflows execute untrusted code from the branch; secrets must not be exposed to untrusted pull requests.

## 2. Assets and security objectives

Assets:
- Tenant records, tasks, membership state, identity subject identifiers.
- Audit events, event ordering, delivery state, and integrity checkpoints.
- Database credentials, signing keys, CI credentials, and cloud identities.
- Source code, migrations, release artifacts, and recovery copies.

Objectives:
- Confidentiality: prevent cross-tenant and unauthorized data access.
- Integrity: prevent unauthorized mutation of tenant data, membership, audit payloads, and migration history.
- Availability: prevent unbounded retries, queue starvation, resource exhaustion, and unsafe recovery.
- Accountability: retain useful, tamper-evident evidence without leaking tokens or secrets.
- Recoverability: restore into a separate environment and reconcile data and audit continuity before cutover.

## 3. Threat scenarios and required controls

| Threat | Required controls | Evidence required before production |
|---|---|---|
| Forged, expired, revoked, or wrong-audience token | Verify signature, issuer, audience, expiry, revocation; fail closed | Negative token test suite against configured identity tenant |
| Client forges role, tenant, or owner | Ignore client role/tenant/owner fields; derive from verified subject and active membership | API contract tests and adversarial request tests |
| Cross-tenant query or IDOR | Tenant-scoped SQL and RLS under non-owner runtime role | PostgreSQL integration tests for read, insert, update, delete and relationship paths |
| Membership revoked during activity | Re-check active membership at transaction/query boundary; fail closed | Revocation race and concurrent request tests |
| Privileged DB role bypasses RLS | No superuser/BYPASSRLS for app, resolver or publisher; separate owner roles | Catalog assertions and grants audit from real runtime identities |
| Audit event omitted on business mutation | Mutation, idempotency record and outbox event in one transaction | Failure injection proving all-or-nothing rollback |
| Duplicate external delivery | At-least-once semantics; stable event ID and consumer idempotency | Duplicate delivery/replay tests with a test-only sink |
| Worker lease expires during delivery | Lease owner check, bounded lease, reclaim policy, idempotent destination | Two-worker contention and stale-lease tests |
| Poison event or destination outage | Bounded exponential backoff, attempt cap, dead-letter state and alert | Failure injection, dead-letter visibility and replay approval test |
| Audit payload altered by publisher | Publisher may update delivery columns only; cannot INSERT/DELETE or alter payload | Column grants and RLS policy assertions |
| Secret leaks through CI or logs | No long-lived secrets in PR workflows; redact sensitive fields; secret scanning | Workflow permission review and secret-scanning evidence |
| Malicious dependency or compromised action | Pin actions by full commit SHA; dependency pinning, SBOM and scanning | Reproducible build evidence and dependency review |
| Backup theft or ransomware | Encryption, separate credentials, independent protected copy, retention controls | Access review and immutable-copy evidence |
| Backup silently unusable | Restore into disposable isolated DB; verify counts, keys, RLS and audit continuity | Repeated restore drill with measured RPO/RTO |
| Unsafe migration or rollback | Reviewed forward migration, pre-migration snapshot, reconciliation, tested rollback strategy | Staging rehearsal and migration sign-off |
| API abuse or resource exhaustion | Request size limits, rate limits, pagination, timeouts, bounded worker batches | Load and abuse tests with defined thresholds |

## 4. Security invariants

- No request-supplied role, tenant ID, owner ID, or reviewer identity is accepted as proof of authority.
- No unverified JWT claims reach authorization logic.
- No database runtime identity has superuser or BYPASSRLS.
- Membership resolver cannot directly enumerate membership records.
- Audit publisher cannot read task data or alter audit event content.
- Business mutation and corresponding outbox event commit or roll back together.
- External delivery is disabled unless a separately approved callback and destination are supplied.
- No production secrets are stored in Git, build artifacts, logs, or test fixtures.
- No migration is applied to production without a verified backup, reviewed plan, rollback rehearsal, and explicit owner approval.
- Failure of identity, membership, database authorization, or required audit persistence is fail-closed.

## 5. Required verification sequence

1. Static review of API, SQL, migrations, dependency pins, and CI permissions.
2. PostgreSQL integration tests using the same privilege classes as runtime, not table-owner or superuser sessions.
3. Cross-tenant adversarial tests for every data access and mutation path.
4. Identity tests for invalid signature, wrong issuer/audience, expiry, revocation, missing membership, inactive membership, and role escalation.
5. Concurrency tests for membership revocation, idempotency conflicts, outbox claiming, lease expiry, duplicate delivery, and worker crashes.
6. Failure injection for database outage, audit failure, destination timeout, poison event, and partial restore.
7. Load tests with documented workload, resource ceilings, latency/error thresholds, and safe stop conditions.
8. Restore rehearsal into a separate disposable database; reconcile row counts, keys, ownership, checksums, RLS, and audit checkpoints.
9. Independent security review and remediation retest.
10. Explicit release approval for a named artifact, environment, migration version, data scope, and rollback plan.

## 6. Residual risks and current status

The following remain unproven until the exact production configuration exists:
- Real identity-provider tenant settings, MFA policy, token revocation behavior, and account lifecycle.
- Production database networking, TLS enforcement, connection pooling, backup retention, point-in-time recovery, and runtime grants.
- Real external audit destination, delivery semantics, retention, legal basis, and access policy.
- Container/image provenance, SBOM retention, signed release artifacts, and production supply-chain controls.
- Rate limiting, abuse protection, load profile, SLOs, alert routing, incident response, RPO and RTO.
- Independent penetration testing and formal threat-model sign-off.

Passing CI is evidence only for the code and isolated test configuration exercised by that run. It is not a production security certification.
