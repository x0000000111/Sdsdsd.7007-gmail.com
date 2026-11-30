# SAADA Roadmap

This roadmap is staged so that each phase has measurable exit criteria. Later phases depend on evidence from earlier phases.

## Phase 0 — Foundation
- [x] Establish repository purpose and security principles.
- [x] Add architecture and staged roadmap.
- [x] Add contribution and vulnerability-reporting guidance.
- [x] Add a basic CI workflow.
- [ ] Review and merge the foundation pull request.

**Exit:** documentation reviewed; CI passes on the proposed branch.

## Phase 1 — Requirements and product scope
- [x] Accept the integrated assistant and orchestration platform direction (ADR 0001).
- [x] Add deterministic in-memory task lifecycle and local action-policy primitives.
- [x] Add dependency-aware planning and a policy-gated local coordinator entry point (planning only).
- [x] Add bounded, one-time, in-memory approval lifecycle primitives.
- [ ] Define target users, primary workflows, and non-goals.
- [ ] Rank capabilities by value, risk, and effort.
- [ ] Define acceptance criteria and data classification.
- [ ] Select the initial application stack based on requirements.

**Exit:** approved product brief and prioritized backlog.

## Phase 2 — Minimal vertical slice
- [x] Implement a local objective-to-task-plan coordinator entry point.
- [x] Add unit tests for task lifecycle, planning, policy, and approval records.
- [x] Draft a versioned OpenAPI 3.1 contract (`docs/api/openapi.yaml`); implementation and contract validation remain pending.
- [ ] Implement one end-to-end user-facing capability.
- [ ] Add authenticated identity and server-side authorization.
- [x] Add bounded request parsing, safe response headers, generic server-error responses, and WSGI integration tests.\n- [ ] Add production-grade error handling, rate limiting, observability, and security tests.

**Exit:** reproducible local development setup and passing tests; production exit still requires provider-backed identity, authorization, hardened hosting, and security review.

## Phase 3 — Data and integrations
- [x] Add a local SQLite task repository prototype with transactional state transitions.\n- [ ] Select and operate production storage only after data needs, scale, and hosting requirements are known.
- [ ] Add schema migrations, backup, restore, and retention tests.
- [ ] Add external integrations through isolated adapters.
- [ ] Store secrets in a managed secret store.
- [ ] Add durable, tamper-resistant approval and audit storage.

**Exit:** documented data lifecycle and tested integration failure modes.

## Phase 4 — Cloud readiness
- [ ] Confirm project, APIs, billing, region, identity, and minimum IAM.
- [ ] Add infrastructure as code and environment separation.
- [ ] Configure budget alerts, logs, metrics, and health checks.
- [ ] Test rollback and recovery in a non-production environment.

**Exit:** reviewed deployment plan and successful staging verification.

## Phase 5 — Controlled release
- [ ] Require pull-request review and green CI.
- [ ] Deploy to staging before production.
- [ ] Use gradual rollout where supported.
- [ ] Monitor service health and maintain a rollback path.

**Exit:** release checklist completed and operational ownership assigned.

## Ongoing
- Dependency and secret scanning.
- Access reviews and key rotation where applicable.
- Reliability, accessibility, and performance improvements.
- Periodic threat modeling and incident exercises.

No phase is considered complete merely because files or workflow definitions exist; completion requires the stated checks and evidence.
