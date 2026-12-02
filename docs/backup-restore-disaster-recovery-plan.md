# SAADA backup, restore, and disaster recovery plan

Status: DESIGN ONLY — no backup job, snapshot, export, restore, cloud resource, database, or production data was accessed or changed.
Branch: `saada/implementation-hardening-2026-12-03`

## 1. Safety objectives

This plan defines how SAADA can prove recoverability without risking the source environment. It does not authorize production backup reads, external exports, paid storage, cloud provisioning, destructive tests, or changes to IAM, retention, or billing.

Principles:
- Preserve the source; validate recovery only against an isolated disposable target.
- Default to read-only access and least privilege.
- No backup destination or storage class is selected until its total cost, residency, encryption, retention, and access model are verified as zero-fee and approved.
- Never put secrets, bearer tokens, raw user content, or unnecessary personal data in backup manifests or logs.
- A successful backup job is not proof of a successful restore.

## 2. Recovery scope and consistency

Inventory each stateful component before implementation:
- PostgreSQL application data and schema/migration version.
- Tenant membership and authorization state.
- Idempotency records and response payload retention.
- Transactional audit outbox and delivery/consumer checkpoints.
- Application configuration required to boot, excluding secret values.
- Identity-provider configuration references and key-rotation dependencies.
- Operational runbooks and compatible application artifact/version.

A recovery set must identify one consistent recovery point. Database data, schema version, audit outbox, and idempotency state must be transactionally consistent. External identity-provider state and any external audit sink require separately documented recovery semantics; do not imply they are covered by a database snapshot.

## 3. Backup design requirements

Before selecting a mechanism, record:
- PostgreSQL provider/version, extensions, encoding, collation, and driver compatibility.
- Backup method (logical dump, physical/base backup, or provider snapshot) and its consistency guarantees.
- Encryption in transit and at rest, key ownership/rotation, and restore-time key availability.
- Destination region/residency, access boundary, retention, deletion, and legal-hold rules.
- Frequency, retention count, expected backup size, restore bandwidth, and egress/operation charges.
- Whether backups are immutable or protected against deletion and ransomware.
- Backup verification method and alert evidence.
- Zero-cost proof for storage, operations, network transfer, key management, and idle resources.

Do not choose a cloud service or configure a schedule until all cost and security gates pass. No credentials or encryption keys belong in repository files.

## 4. Restore procedure (isolated only)

1. Obtain explicit authorization for a specific backup artifact and a disposable, isolated restore target.
2. Verify artifact provenance, checksum/signature, encryption metadata, schema version, and compatibility before import.
3. Provision no target unless it is confirmed disposable and zero-cost; otherwise use an already-approved local test instance.
4. Restore without network access to production or external identity/audit destinations.
5. Apply migrations only in the disposable target and record exact migration versions.
6. Use a non-owner runtime role with least privilege; verify no SUPERUSER or BYPASSRLS and no table ownership.
7. Validate schema, row counts by safe aggregate, constraints, indexes, RLS and FORCE RLS, grants, and tenant isolation.
8. Verify representative tenant-scoped reads and writes using synthetic fixtures only.
9. Verify idempotency replay/conflict behavior and transaction rollback semantics.
10. Verify audit outbox continuity, event identifiers, ordering guarantees, and duplicate-delivery handling without sending events to a real sink.
11. Run application compatibility and readiness checks against the isolated target.
12. Record elapsed time, recovery point, errors, and evidence; destroy the disposable target only after evidence capture and explicit cleanup authorization.

Never restore over production, reuse production credentials, or connect a restored copy to live queues, email, payment, identity, or webhook systems.

## 5. Recovery objectives and evidence

RPO and RTO remain **UNSET** until measured in a representative approved environment.
- RPO: measure the age of the latest recoverable consistent backup at the time of a simulated failure.
- RTO: measure from declared recovery start to verified service readiness and isolation checks.
- Measure backup duration, restore duration, validation duration, artifact size, and any transfer/compute/storage cost.
- Record the exact source version, backup identifier/checksum, target version, migration level, test suite, operator, timestamps, and outcome.
- Do not include secrets, raw records, or user identifiers in evidence.

A drill passes only when integrity, schema compatibility, tenant isolation, authorization boundaries, audit continuity, and application readiness all pass. A partial restore is a failure, not a qualified success.

## 6. Failure modes and response

| Failure | Required response |
|---|---|
| Missing or corrupt artifact | Stop; preserve evidence; mark recovery unavailable |
| Encryption key unavailable | Stop; do not weaken encryption or copy keys into logs |
| Schema/migration mismatch | Restore to isolated target only; resolve compatibility before retry |
| RLS or tenant-isolation failure | Critical security failure; block release and preserve evidence |
| Audit gap or outbox inconsistency | Block release; reconcile from authoritative evidence, never fabricate events |
| Restore exceeds measured RTO | Record breach; revise architecture and repeat approved drill |
| Unexpected fee or resource creation | Stop automation; do not proceed without owner approval |
| Accidental connection to live service | Stop immediately, isolate target, preserve incident evidence |

## 7. Required tests before release

- Backup artifact checksum and provenance verification.
- Encrypted backup and restore with approved key access.
- Schema, migration, extension, and index compatibility.
- RLS and FORCE RLS under non-owner, non-BYPASSRLS runtime role.
- Cross-tenant read/write denial tests.
- Membership and role integrity checks.
- Idempotency key replay and conflict checks.
- Audit outbox completeness and duplicate delivery behavior.
- Application boot, liveness, readiness, and representative request checks.
- Secret and personal-data redaction in drill logs/evidence.
- Restore target isolation from production and all external side effects.
- Measured RPO/RTO and cost verification.
- Cleanup verification for the disposable target.

## 8. Release gate and current status

Current evidence does not establish a configured backup system, a recoverable backup artifact, a successful restore, measured RPO/RTO, or a tested disaster-recovery process. No database or cloud environment was accessed for this document.

**Release decision: NO-GO** until an approved zero-cost backup mechanism exists, a restore drill passes in isolation, tenant isolation and audit continuity are proven, and recovery objectives are measured.

## 9. Next safe sequence

1. Confirm the actual database provider/version and migration inventory using read-only evidence.
2. Select a local or existing zero-cost disposable PostgreSQL test target; do not create paid infrastructure.
3. Build synthetic fixtures and automated restore/isolation tests.
4. Execute the drill only after the exact artifact, target, and cleanup steps are approved.
5. Update release gates with measured evidence; do not claim recovery readiness before then.
