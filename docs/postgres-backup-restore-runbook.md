# SAADA PostgreSQL backup and restore runbook

## Status and safety boundary

This is an operator runbook, not evidence that a backup exists or that a restore has been performed. No production database, cloud storage, billing account, IAM policy, or external destination is configured by this document. Execute only after the database owner approves the exact source, destination, retention, encryption, and maintenance window.

Never restore over the source database during a test. Use a newly created, isolated database with a different name and no application traffic.

## Required decisions before production use

The service owner must explicitly set and record:
- Recovery point objective (RPO) and recovery time objective (RTO).
- Backup frequency, retention period, legal retention/deletion requirements, and data classification.
- Encryption at rest and in transit, key ownership, rotation, recovery escrow, and authorized operators.
- Whether point-in-time recovery (PITR) and WAL archiving are required.
- Approved backup destination, region, access policy, and expected storage/egress cost.
- Restore approver and independent verifier.

Do not infer or silently choose these values. SAADA's zero-cost policy means no paid storage, managed backup, or cloud resource may be enabled automatically.

## Logical backup procedure

Run from a controlled operator environment with PostgreSQL client tools matching the server major version. Use a dedicated least-privilege backup identity and a protected connection secret mechanism; do not place passwords in command history or process arguments.

```sh
umask 077
export DATABASE_URL='postgresql://<backup-user>@<approved-host>:5432/<database>'
export BACKUP_FILE='<approved-private-path>/saada-<UTC-timestamp>.dump'

pg_dump --format=custom --no-owner --no-acl \
  --file "$BACKUP_FILE" "$DATABASE_URL"

pg_restore --list "$BACKUP_FILE" >/dev/null
sha256sum "$BACKUP_FILE" > "$BACKUP_FILE.sha256"
sha256sum --check "$BACKUP_FILE.sha256"
```

The placeholders must be replaced only after approval. Keep the dump and checksum in the same protected backup set. Encrypt before transfer or storage using the organization's approved key-management process. Verify the encrypted artifact after transfer. Never commit backups, connection strings, tokens, or key material to Git.

A logical dump does not by itself provide point-in-time recovery. If PITR is required, separately design, secure, monitor, and test base backups plus continuous WAL archiving.

## Isolated restore drill

1. Provision or identify an approved disposable PostgreSQL instance/database. Confirm it is not the source and has no production application traffic.
2. Verify the backup checksum and decryption using the approved key process.
3. Create a fresh empty target database. Do not reuse a database containing data.
4. Restore using the migration/restore identity and inspect all errors:

```sh
createdb '<isolated-restore-database>'
pg_restore --exit-on-error --no-owner --no-acl \
  --dbname='<isolated-restore-database>' "$BACKUP_FILE"
```

5. Validate schema and migration state, table counts, tenant boundaries, active/inactive membership behavior, RLS policies, sequences, indexes, and outbox delivery states.
6. Run the repository's PostgreSQL SQL tests against the restored database, after reviewing whether the test fixtures are safe for that disposable target.
7. Verify application-role access using separately provisioned test identities. Confirm the application cannot bypass RLS and the publisher cannot modify audit event content.
8. Record elapsed restore time, failures, data-loss window, validation results, operator, approver, and backup checksum.
9. Destroy the disposable restore target and its temporary credentials after evidence is retained according to policy.

## Recovery and incident controls

- Declare an incident and obtain an explicit recovery decision before any production restore or failover.
- Preserve the original database and relevant logs for investigation; do not overwrite or delete evidence.
- Compare the chosen restore point against the approved RPO and obtain owner sign-off for any known data loss.
- Restore into a new target first, validate, then use a separately approved cutover plan. Cutover, DNS changes, credential rotation, and application writes are separate sensitive actions.
- Reconcile audit outbox events carefully. Delivery is at-least-once; downstream consumers must deduplicate using stable `event_id`. Never blindly replay all pending events into an external system.
- After recovery, confirm membership revocation, tenant isolation, audit continuity, backup monitoring, and rollback criteria.

## Evidence record template

Record outside the repository in the approved operations system:
- Drill identifier and UTC start/end time
- Source backup identifier and SHA-256 checksum
- Source/target environment classification (never credentials)
- PostgreSQL major/minor versions
- RPO/RTO objectives and measured results
- Migration/schema validation result
- RLS and four-role authorization validation result
- Outbox pending/delivered/dead-letter counts
- Exceptions, approver, operator, and remediation owner

## Current implementation boundary

The repository contains migrations, RLS tests, and a disposable PostgreSQL CI workflow. It does not contain a production backup scheduler, backup destination, encryption-key integration, PITR/WAL configuration, retention automation, or a verified restore artifact. Production recovery readiness therefore remains **not approved** until an operator performs and records a restore drill against an explicitly approved environment.
