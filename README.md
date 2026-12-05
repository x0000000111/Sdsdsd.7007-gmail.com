# SAADA Internal Engine

## Rebuild implementation baseline

- Canonical API contract: [contracts/openapi.yaml](contracts/openapi.yaml)
- PostgreSQL tenant-scoped schema and transactional audit outbox: [database/migrations/0001_initial.sql](database/migrations/0001_initial.sql)
- Execution and release gates: [docs/implementation-sequence.md](docs/implementation-sequence.md)
- Architecture decision: [docs/cloud-native-rebuild-architecture.md](docs/cloud-native-rebuild-architecture.md)

These are reviewed implementation foundations, not evidence of provisioned cloud infrastructure or a production deployment.

## Cloud-native rebuild

The proposed production architecture and gated implementation sequence are documented in [the cloud-native rebuild ADR](docs/cloud-native-rebuild-architecture.md). This is a design baseline, not a claim that cloud infrastructure has been provisioned or deployed.


SAADA is a read-only-by-default orchestration foundation. Version 0.2.0 adds an authenticated WSGI task API, fail-closed role checks, scoped single-use approvals, a verifiable local audit chain, an optional Firebase Identity Platform verifier, and a connector contract that rejects writes.

## Development

```bash
python -m pip install pytest
python -m pytest -q
```

## Identity boundary

The API accepts claims only from an injected trusted identity verifier. The optional Firebase adapter uses the Firebase Admin SDK to verify ID-token signatures and revocation with Application Default Credentials. See [identity-platform setup](docs/identity-platform-setup.md). A production deployment must configure the identity tenant, MFA policy, HTTPS, ADC runtime identity, and tenant-specific authorization. Never pass decoded-but-unverified JWT claims to the API.

## Roles

- `reader`: read and inspect tasks.
- `operator`: reader permissions plus task creation.
- `security_reviewer`: read and security review.

Unknown roles and actions are denied. Sensitive operations such as deploy, IAM, billing, deletion and external writes are not implemented by this package.

## Approvals and audit

Task records are isolated by the verified identity subject; API clients cannot select or override the owner. Existing unscoped SQLite task rows are quarantined under a legacy sentinel and are not returned to authenticated users. `TaskRepository.backup_to(path)` creates a temporary SQLite backup, runs `PRAGMA integrity_check`, and atomically replaces the destination only after verification; the destination directory must already exist and must not be the live database. Backup files should be stored with restrictive filesystem permissions and copied to an independent protected location. Recovery should be validated against a separate database before any operational cutover. Approval records are scoped to subject, action, resource and the named reviewer, expire, and can be consumed once. Authenticated task endpoints fail closed with `503 audit_unavailable` if `audit_log` is omitted or its append operation fails; no task read or write is performed without a successful audit append. Construct `SaadaApplication(repository, identity_verifier, identity_project_id, audit_log)` with a durable audit implementation for production, and fail application startup if that dependency is unavailable. Authorized and role-denied task actions are recorded without storing bearer tokens. The included SQLite audit log forms a SHA-256 chain and serializes concurrent writes. This detects modification but is not immutable against an attacker who can rewrite the database; production requires remote append-only storage and independent retention controls.

## Security threat model

See [the SAADA threat model and security acceptance gates](docs/security-threat-model.md). It defines trust boundaries, attack scenarios, required controls, verification evidence, and residual production risks.

## Operations and recovery

See [the isolated operations and recovery runbook](docs/operations-recovery-runbook.md) for role boundaries, backup/restore rehearsal steps, outbox operations, incident stop conditions, and production release gates. It is a procedure only; no live backup or restore has been run.

## Connector safety

All connectors start unconfigured and read-only. No cloud resources, IAM, billing, deployments, third-party services or phone files are changed by this repository change.

## Production blockers

Configure a real identity tenant and MFA policy, deploy under a least-privilege runtime identity, add remote audit retention, secrets management, tenant isolation, backup/restore tests, branch protection, dependency scanning and independent security review before production.


## Audit integrity key

To detect edits to existing SQLite audit events, configure
`SAADA_AUDIT_HMAC_KEY` as a random secret of at least 32 bytes, held outside
the database and source control (for example, in a managed secret store). HMAC-SHA256
prevents an attacker without the key from recomputing valid event hashes, but it does
not prevent deletion or truncation of the database. For that, periodically store the
latest event hash in an independent protected system and pass the
trusted hash to `AuditLog.verify(expected_head_hash=...)`. An empty or truncated local
database otherwise looks like a shorter valid history. Key rotation and checkpoint
retention require an independently designed operational procedure.

Approval issuance and redemption require a token verified by the configured identity
verifier, with the `saada_role=security_reviewer` claim. Caller-supplied reviewer IDs
and roles are not accepted as proof of identity.
