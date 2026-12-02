# SAADA production release gates

This is the authoritative stop/go checklist for the cloud-native rebuild. A checked box requires retained evidence (link, command output, test report, or change record). A plan or successful GitHub commit is not evidence of a live service.

## Current release decision

**NO-GO — do not deploy production.** The repository contains the architecture baseline, API contract, and initial PostgreSQL schema. It does not yet contain a verified production runtime, provisioned cloud resources, or successful end-to-end recovery evidence.

## Required gates

### 1. Application and API
- [ ] Implement the API described by contracts/openapi.yaml without changing its response envelope or authorization semantics.
- [ ] Implement PostgreSQL-backed task, membership, audit-outbox, and idempotency repositories.
- [ ] Resolve tenant membership using a verified identity subject before applying tenant-scoped RLS context. Never trust tenant or subject IDs supplied by clients.
- [ ] Decide and test tenant access semantics. The initial task policy is owner-only; it does not grant tenant administrators access to other members' tasks.
- [ ] Add migration ordering, locking, rollback strategy, and schema-version tracking.
- [ ] Pass unit, API contract, authorization, concurrency, and PostgreSQL integration tests.

### 2. Identity and database security
- [ ] Verify Firebase Identity Platform / Google identity tokens, issuer, audience, expiry, and signing keys.
- [ ] Enforce tenant membership, active status, role permissions, and MFA policy where required.
- [ ] Use separate migration and runtime database roles. Runtime role must not own tables and must not have BYPASSRLS.
- [ ] Review every RLS policy, including membership bootstrap, under missing, malformed, and cross-tenant context.
- [ ] Store credentials only in Secret Manager; use workload identity rather than long-lived service-account keys.
- [ ] Complete independent security review and dependency/image scanning.

### 3. Cloud infrastructure
- [ ] Provision infrastructure from reviewed Terraform for the approved Google Cloud project and region.
- [ ] Provision Cloud Run, Cloud SQL for PostgreSQL, private networking, service accounts, Secret Manager, Cloud Storage, and required queues.
- [ ] Configure Cloud SQL HA, automated backups, point-in-time recovery, and connection limits.
- [ ] Configure Cloud Run health/readiness checks, instance bounds, concurrency, timeouts, and graceful shutdown.
- [ ] Configure least-privilege IAM and verify no public database access.
- [ ] Build and scan an immutable image; deploy by image digest.

### 4. Audit, operations, and recovery
- [ ] Deliver the transactional audit outbox to a separately restricted, retention-protected destination; alert on delivery lag and failures.
- [ ] Configure structured logs, metrics, dashboards, uptime checks, and actionable alerts.
- [ ] Define SLOs, incident ownership, escalation, and rollback procedures.
- [ ] Restore a backup into an isolated environment; reconcile row counts and checksums and retain signed evidence.
- [ ] Test point-in-time recovery, application rollback, and queue redelivery.
- [ ] Verify tenant isolation and audit completeness after restore.

### 5. Data migration and release
- [ ] Inventory and classify existing data and ownership.
- [ ] Produce a repeatable, idempotent migration with source/target counts and checksums; quarantine ambiguous ownership rather than guessing.
- [ ] Rehearse migration and rollback in non-production.
- [ ] Obtain owner approval of the exact release, migration window, and rollback plan.
- [ ] Deploy to staging, run smoke/security/load tests, then deploy production.
- [ ] Verify live health, authentication, tenant isolation, task lifecycle, audit delivery, monitoring, and restore readiness after deployment.

## Required evidence record

For each completed gate, record gate name, operator, UTC timestamp, commit or image digest, environment, test/command, result, and durable evidence link. Never paste credentials, private keys, access tokens, or secret values into this record.

## Safe stopping rule

If any gate is incomplete, ambiguous, or lacks evidence, keep production deployment disabled. Do not mark the service complete merely because the repository or pull request is complete.
