# SAADA implementation plan

**Status:** planning baseline; no production readiness is implied.

This plan turns the existing local prototype into a secure, operable platform. Work must remain on a feature branch until the corresponding acceptance evidence is reviewed. A green unit-test run is necessary but never sufficient for production approval.

## Delivery principles

- Keep `main` unchanged until review and explicit release approval.
- Deny by default; use least privilege and short-lived credentials.
- Separate identity, authorization, approval, planning, and execution.
- Treat external side effects as privileged operations requiring authenticated authorization.
- Never store credentials, private keys, personal data, or production secrets in Git.
- Every stage produces tests, operational evidence, rollback steps, and an owner.

## Stage 0 — repository and supply-chain baseline

Deliverables:
- Protect `main` and the active development branch with required pull-request review and required CI checks.
- Pin third-party GitHub Actions to verified immutable commit SHAs.
- Add dependency and secret scanning; define supported Python versions and dependency policy.
- Define repository license and data classification before inviting contributors or publishing reusable packages.

Acceptance:
- Direct pushes to protected branches are blocked.
- Required checks must pass before merge.
- Secret scanning test fixtures contain fake values only; no real secrets are committed.
- Repository ownership and release approvers are documented.

## Stage 1 — identity and authorization

Deliverables:
- Select an authoritative identity provider and document account recovery and MFA requirements.
- Validate issuer, audience, signature, expiry, and key rotation for authentication tokens.
- Derive actor identity only from verified authentication context.
- Implement server-side RBAC and resource/tenant scoping; reject unknown roles and permissions.
- Add authorization tests for unauthenticated, unauthorized, cross-tenant, expired, and revoked identities.

Acceptance:
- No shared bearer token is used as production user identity.
- Every protected route checks identity and resource authorization.
- Cross-tenant access tests fail closed.

## Stage 2 — trusted approvals and controlled execution

Deliverables:
- Expose approval workflows only after authenticated identity and authorization exist.
- Bind approval to immutable action, resource, requester, expiry, and policy version.
- Require a distinct authorized approver for sensitive actions.
- Use atomic one-time consumption, replay protection, and idempotency keys.
- Re-check policy and approval immediately before execution.
- Keep planning separate from execution; default to dry-run.

Acceptance:
- Forged, expired, replayed, modified, self-approved, and unauthorized requests are rejected.
- No execution occurs when approval or policy verification is unavailable.
- Every execution has a correlated audit record.

## Stage 3 — durable data and audit

Deliverables:
- Choose managed database/storage based on data model, region, recovery objectives, and cost.
- Define encryption in transit and at rest, retention, deletion, and access controls.
- Forward audit events to a separately access-controlled remote destination.
- Add automated backups, restore procedures, and tested recovery objectives.

Acceptance:
- A documented restore drill succeeds in an isolated environment.
- Audit delivery failures alert and cannot silently authorize an action.
- Privileged application identities cannot rewrite historical audit records.

## Stage 4 — service operations

Deliverables:
- Replace the development WSGI server with a supported production serving stack behind TLS and a managed ingress.
- Add rate limits, request size limits, timeouts, health/readiness probes, structured logs, metrics, tracing, and alerting.
- Implement background workers with bounded retries, dead-letter handling, idempotency, and graceful shutdown.
- Add incident response, key rotation, rollback, and service ownership runbooks.

Acceptance:
- Load, failure, restart, and dependency-outage tests pass in isolated staging.
- No secret or sensitive payload is written to logs.
- Operators can detect, diagnose, stop, and roll back a failed release.

## Stage 5 — cloud staging and release

Deliverables:
- Confirm exact Google Cloud project, billing owner, region, APIs, data residency, budget alerts, and rollback plan.
- Use dedicated runtime identities and least-privilege IAM; prefer workload identity federation or short-lived credentials.
- Provision isolated development, staging, and production environments using reviewed infrastructure as code.
- Run threat modeling, penetration testing, privacy review, and disaster-recovery exercises.

Acceptance:
- Staging deployment is reproducible and isolated from production data.
- IAM and network access are reviewed and evidenced.
- Production release requires explicit human approval after all gates pass.

## Stage 6 — product and agent capabilities

Deliverables:
- Confirm the first user workflows and define measurable outcomes.
- Build a central coordinator with typed task contracts, bounded planning, budgets, timeouts, and cancellation.
- Add specialist agents behind narrow, permission-scoped tools.
- Require human confirmation for payments, messages, account changes, deployments, data deletion, and other consequential actions.
- Add evaluations for quality, safety, cost, latency, and failure recovery.

Acceptance:
- Agents cannot expand their own permissions or bypass approval gates.
- Tool calls are scoped, logged, rate-limited, and testable.
- Users can inspect plans, approve actions, cancel work, and understand failures.

## Current verified baseline

The repository documents a local Python prototype with task planning, a local WSGI API using a shared bearer token, SQLite task/approval/audit primitives, and CI checks. The repository documentation explicitly says there is no managed identity provider, production RBAC/tenant isolation, remote immutable audit, managed secrets, automated backup/restore, cloud deployment, external action executor, or independent production security review.

## Release rule

Do not merge or deploy solely because tests pass. Keep the pull request in draft until security, operational, product, cloud, and human-approval gates have evidence and named owners.
