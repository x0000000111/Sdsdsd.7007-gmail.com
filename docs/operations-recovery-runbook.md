# SAADA operations and recovery runbook

Status: documentation and rehearsal procedure only. No live database, cloud project, IAM policy, secret, billing setting, or external destination is configured by this document.

## 1. Operating boundary

- Default all connectors and external systems to read-only.
- Never run these examples against production as-is. Replace placeholders only in an explicitly approved, isolated environment.
- Never place passwords, access tokens, service-account keys, connection strings, or personal data in shell history, CI logs, tickets, or this repository.
- Do not use a PostgreSQL superuser for application traffic. Migration, resolver, app-runtime, and audit-publisher identities are separate.
- Stop if the target host, database name, tenant mapping, backup provenance, or restore destination cannot be independently verified.
- A successful backup command is not proof of recoverability. Only a restore into a separate isolated database followed by verification is evidence.

## 2. Roles and permissions acceptance matrix

| Identity | Allowed | Must not have |
|---|---|---|
| Migration operator | Apply reviewed numbered migrations in an isolated maintenance window | Runtime application traffic; broad human access to tenant data |
| Membership resolver | Execute the fixed active-membership resolver | Direct membership-table reads; task or audit payload reads |
| App runtime | Tenant-scoped task and idempotency operations; append transactional outbox events | BYPASSRLS, membership administration, DDL, IAM, billing, deployment |
| Audit publisher | Read outbox events and update delivery-state columns under its lease | Task, tenant, membership reads; INSERT/DELETE; payload mutation |
| Reader | Read authorized tenant-owned resources | Create, mutate, administer, export, deploy |
| Operator | Reader permissions plus explicitly allowed task creation | Membership administration, IAM, billing, deployment, destructive actions |
| Security reviewer | Read/inspect and security-review actions | Task creation unless separately authorized; membership administration |
| Tenant admin | Current API's reader/operator actions only | Implied global administration, IAM, billing, deployment, destructive actions |

A role label is not proof of identity. Every request must use a verified subject and a fresh active-membership lookup. Unknown roles and actions are denied.

## 3. Backup rehearsal (isolated environment only)

Use a dedicated backup identity and a protected destination outside the database host. The destination must have restrictive filesystem permissions and encryption at rest appropriate to the data classification.

Example using a placeholder connection service configured outside source control:

```sh
umask 077
pg_dump --format=custom --no-owner --no-acl \
  --dbname="$SAADA_BACKUP_DSN" \
  --file="$BACKUP_DIR/saada-$(date -u +%Y%m%dT%H%M%SZ).dump"
sha256sum "$BACKUP_DIR"/saada-*.dump
pg_restore --list "$BACKUP_DIR/saada-YYYYMMDDTHHMMSSZ.dump" >/dev/null
```

Controls:
1. Verify the source environment and database identifier using an independently trusted inventory.
2. Verify that the backup destination is not inside the live database directory and is not publicly accessible.
3. Record backup timestamp, source environment identifier, schema migration version, checksum, operator, and result in the protected operations record.
4. Copy the encrypted backup to an independent protected location using an approved mechanism.
5. Do not commit dumps, checksums tied to sensitive datasets, or backup metadata containing personal information to Git.

## 4. Restore rehearsal (separate disposable database)

Restore only into a newly created, isolated, empty database whose name and host have been checked by a second reviewer. Do not overwrite or rename the source database.

```sh
createdb "$SAADA_RESTORE_DB"
pg_restore --exit-on-error --no-owner --no-acl \
  --dbname="$SAADA_RESTORE_DSN" \
  "$BACKUP_FILE"
```

Then verify, without changing the source:
- Migration history matches the expected reviewed release.
- Required schemas, tables, constraints, indexes, functions, and policies exist.
- Row counts and key relationships reconcile with the protected backup manifest.
- Tenant-boundary tests prove that one tenant cannot read or mutate another tenant's rows.
- Membership revocation takes effect for subsequent statements.
- Audit event IDs, ordering, and expected hash/checkpoint continuity reconcile.
- The app runtime, resolver, and publisher roles retain their least-privilege attributes and grants.
- A sample application-level read succeeds only for the expected test tenant and subject.
- Outbox events are neither silently lost nor delivered to a real external destination during the rehearsal.

A restore rehearsal is failed if any count, checksum, ownership mapping, audit checkpoint, privilege, or RLS result is unexplained. Preserve the evidence and stop; do not cut over.

## 5. Recovery objectives and release gate

RPO and RTO are intentionally **not assigned** in this repository. They require an owner-approved business impact assessment, backup cadence, retention policy, and measured restore duration. Do not invent targets.

Before any production cutover, record:
- Approved RPO and RTO, with evidence from repeated restore drills.
- Data inventory, tenant mapping, retention and deletion policy.
- Independent security review and threat-model closure.
- Backup encryption, access review, retention lock/immutability where appropriate, and restore proof.
- Migration reconciliation and rollback rehearsal.
- Monitoring, alert routing, incident owner, and on-call procedure.
- Exact deployment artifact, migration version, rollback conditions, and explicit owner approval.

## 6. Audit outbox operations

- The publisher is at-least-once. Consumers must deduplicate on stable `event_id`.
- Acknowledge only with the current lease owner. A lost lease is not a successful delivery acknowledgement.
- Retry with bounded exponential backoff; exhausted events must remain visible in the dead-letter state.
- Alert on oldest pending event age, repeated failures, dead-letter count, expired leases, and delivery lag.
- Do not include raw event payloads, bearer tokens, secrets, or full exception traces in alerts.
- Keep the delivery callback unconfigured until a destination, data minimization, retention, access, legal basis, and explicit external-write approval have been reviewed.
- Replaying dead-letter events is a separately approved operation and must preserve event IDs and record an operator audit trail.

## 7. Incident stop conditions

Immediately stop migration, restore, or publisher activity if:
- The environment or tenant identity is uncertain.
- RLS is disabled, bypassed, or cannot be demonstrated under the real runtime role.
- A role has unexpected superuser, BYPASSRLS, DDL, or cross-tenant privileges.
- Audit writes fail, event order/checkpoints diverge, or a publisher lease is lost unexpectedly.
- A restore produces unexplained row-count, checksum, ownership, or audit discrepancies.
- A secret or personal data appears in logs, Git history, or an unapproved destination.

Preserve non-sensitive diagnostic evidence, notify the designated security owner through the approved channel, and do not attempt an unreviewed repair.

## 8. Current evidence boundary

CI against a disposable PostgreSQL service demonstrates that the tested migrations and test cases execute in that temporary environment. It does not prove that a live database is backed up, recoverable, correctly configured, or safe to migrate. No production database, Google Cloud resource, Firebase tenant, Microsoft tenant, external audit sink, IAM binding, or billing configuration is changed by this runbook.
