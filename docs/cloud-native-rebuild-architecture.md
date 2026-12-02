# SAADA Cloud-Native Rebuild — Architecture Decision Record

Status: Proposed implementation baseline
Date: 2026-12-02
Branch: `rebuild/saada-cloud-native-v1`

## Objective

Rebuild SAADA on one coherent, production-oriented architecture. Preserve the existing repository as the source of truth during migration; do not merge incompatible runtime/API branches or cut over until data recovery and security gates pass.

## Chosen architecture

- **Application runtime:** stateless Python API on Google Cloud Run, deployed from an immutable Artifact Registry image. Run as a dedicated least-privilege service account; require HTTPS and authenticated ingress.
- **Primary database:** Cloud SQL for PostgreSQL (regional HA where the selected region supports it). Use managed connection pooling, automated maintenance, point-in-time recovery, and schema migrations. Do not use local SQLite as production state.
- **Tenant isolation:** every tenant-owned row carries a non-null tenant ID and owner/subject; enforce authorization in the service layer and PostgreSQL row-level security where practical. Derive identity only from verified Identity Platform tokens; never accept tenant/owner/role from request bodies.
- **Identity:** Firebase Identity Platform / Google identity verification with issuer, audience, signature, expiry, revocation, tenant and role checks. Enforce MFA for privileged users. Separate human identities from runtime service identities.
- **Audit:** append-only audit events written transactionally through an outbox in PostgreSQL, then exported to a separately permissioned retention destination (Cloud Logging / protected Cloud Storage bucket with retention lock where policy permits). Never log bearer tokens or secrets. Alert on audit delivery failures and integrity-check failures.
- **Secrets:** Secret Manager with version pinning/rotation policy and runtime-only access. No secrets in Git, images, build logs, or environment files.
- **Files and backups:** private Cloud Storage buckets with uniform bucket-level access, encryption, lifecycle rules, versioning/retention as required. Database backups and PITR are primary recovery mechanisms; periodic encrypted exports are independent recovery copies.
- **Observability:** structured JSON logs, Cloud Monitoring metrics, uptime checks, error-rate/latency dashboards, alert policies, trace correlation and actionable runbooks.
- **Delivery:** Terraform-managed infrastructure, separate dev/staging/prod projects, Cloud Build or GitHub Actions with workload identity federation (no long-lived service-account keys), image scanning, SBOM, pinned dependencies, signed/reproducible release artifacts, and staged rollout with rollback.
- **Background work:** Cloud Tasks for retryable HTTP jobs and Pub/Sub for event fan-out; idempotency keys, bounded retries, dead-letter handling and observable job state. Do not rely on in-process background threads in Cloud Run.

## API contract — single source of truth

Adopt one versioned contract and generate/validate OpenAPI against implementation. Initial endpoints:

- `GET /health/live` — process liveness only; no credentials or dependencies.
- `GET /health/ready` — readiness including database and required audit dependencies.
- `GET /v1/tasks` — list only rows authorized for the verified tenant and subject.
- `POST /v1/tasks` — create with validated title/description/priority; server assigns ID, tenant and owner.
- `POST /v1/tasks/{task_id}/transitions` — validated state-machine transition; owner/tenant-scoped lookup; idempotency key; audit outbox event.
- All mutating routes require CSRF protection when cookie sessions are used, strict JSON/content limits, rate limits, and explicit role/action policy.

Responses use one documented envelope consistently. The UI must consume the same generated OpenAPI client; do not maintain parallel response shapes such as `{items}` and `{tasks}`.

## Data migration and recovery

1. Inventory every existing SQLite database, audit log, export, and attachment. Record checksums and provenance before copying.
2. Create an encrypted, access-restricted, immutable pre-migration snapshot. Never overwrite the source.
3. Import into an isolated staging database with explicit legacy-tenant quarantine; do not silently assign ownership to a user.
4. Compare row counts, primary keys, relationships, timestamps, and checksums. Produce a migration report.
5. Run restore drills into a separate database and verify application-level reads and audit continuity.
6. Obtain owner approval for any ambiguous ownership mapping or destructive cleanup.
7. Cut over only after reconciliation, restore proof, and rollback rehearsal.

## Security and release gates

- No public production deployment until the threat model and independent security review are complete.
- No production secrets or IAM bindings are created by application code.
- No wildcard IAM roles; runtime identity gets only required database, secret, storage and telemetry permissions.
- Enable branch protection, required CI, dependency and container scanning, secret scanning, code review and signed releases.
- Test tenant-boundary denial, role denial, token expiry/revocation, audit failure behavior, rate limits, request validation, idempotency, migrations and rollback.
- Verify backups with scheduled restore tests; a successful backup job alone is not proof of recoverability.
- Define SLOs, alert thresholds, incident contacts, retention periods, RPO and RTO before production.

## Implementation sequence

1. **Foundation:** freeze one OpenAPI contract, data model, tenant model and state machine; add integration tests.
2. **Persistence:** implement PostgreSQL repository and migrations; add transactionally coupled audit outbox.
3. **Identity and policy:** verify Identity Platform tokens and tenant membership; implement deny-by-default authorization.
4. **Runtime and UI:** stateless Cloud Run service and dashboard client generated from the same OpenAPI document.
5. **Operations:** Terraform, Secret Manager, Cloud Storage, monitoring, alerts, backup/restore automation and runbooks.
6. **Validation:** CI, staging end-to-end tests, load tests, threat review, restore drill and rollback rehearsal.
7. **Release:** explicit owner approval, controlled rollout, smoke tests and post-deploy monitoring.

## Current limitations and non-claims

This repository branch is a design baseline only. It does not provision Google Cloud resources, migrate production data, configure IAM/secrets, run restore drills, or deploy a service. Those actions require authenticated Google Cloud access and project-specific decisions. Existing PRs with incompatible repository/API contracts must not be combined or deployed as-is.

## Acceptance criteria

- One OpenAPI contract passes schema and implementation contract tests.
- PostgreSQL integration tests prove tenant isolation and transaction semantics.
- Audit events are durable, independently retained and alertable.
- Automated backup plus scheduled restore drill meets documented RPO/RTO.
- Terraform plan is reviewed; no secrets or broad IAM grants.
- Staging E2E, security, load, rollback and monitoring checks pass.
- Production release is explicitly approved and verifiably healthy.
