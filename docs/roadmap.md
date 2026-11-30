# SAADA Roadmap

This roadmap distinguishes implemented local prototypes from production-ready controls. A checked item means code and tests exist; it does not imply production readiness.

## Phase 0 — Foundation
- [x] Establish repository purpose and security principles.
- [x] Add architecture, roadmap, contribution, and vulnerability-reporting guidance.
- [x] Add a basic CI workflow.
- [ ] Complete independent review and merge the foundation pull request.

**Exit:** reviewed documentation and green CI on the proposed branch. Merge remains an explicit maintainer action.

## Phase 1 — Product scope
- [x] Record the integrated assistant/orchestration direction (ADR 0001).
- [x] Implement deterministic task lifecycle, dependency-aware planning, and local coordinator primitives.
- [x] Add local action policy and bounded approval lifecycle.
- [ ] Confirm target users, workflows, non-goals, data classification, and acceptance criteria.
- [ ] Prioritize the product backlog and select the initial user experience.

**Exit:** product requirements reviewed and prioritized.

## Phase 2 — Local vertical slice
- [x] Implement task repository and local task HTTP endpoints.
- [x] Add WSGI integration tests and bounded request parsing.
- [x] Reject duplicate JSON keys and non-standard JSON constants.
- [x] Return method-not-allowed for known routes with unsupported methods.
- [x] Draft OpenAPI 3.1 contract and distinguish implemented routes from design-only routes.
- [ ] Add a real identity provider and server-side authorization.
- [ ] Add rate limiting, request correlation, structured operational telemetry, and deeper security tests.
- [ ] Build an accessible user-facing interface.

**Exit:** reproducible local workflow with authenticated identity and reviewed authorization model. Current shared-token prototype does not meet this exit.

## Phase 3 — Durable data and controls
- [x] Add local SQLite task persistence with transactional state transitions.
- [x] Add local SQLite approval persistence with expiry and one-time consumption.
- [x] Add local audit persistence and database-level update/delete prevention triggers.
- [ ] Add schema migrations and concurrency/race tests.
- [ ] Add encrypted managed storage, automated backups, restore drills, and retention policy.
- [ ] Move audit records to a remotely protected append-only destination.
- [ ] Bind approval decisions to authenticated principal identities and a trusted execution gateway.

**Exit:** tested recovery and production-grade identity-bound authorization and audit controls. Local SQLite alone does not meet this exit.

## Phase 4 — Cloud readiness
- [ ] Confirm the exact Google Cloud project, billing, APIs, region, identity, and minimum IAM.
- [ ] Review and approve infrastructure-as-code changes.
- [ ] Separate development, staging, and production environments.
- [ ] Configure secrets management, budget alerts, monitoring, and incident ownership.
- [ ] Verify rollback and recovery in an isolated staging project.

**Exit:** reviewed deployment plan and successful staging evidence.

## Phase 5 — Controlled release
- [ ] Complete independent security and privacy review.
- [ ] Require reviewed pull requests and green CI.
- [ ] Deploy to staging, validate, and obtain explicit production authorization.
- [ ] Use gradual rollout and a tested rollback path.
- [ ] Assign operational ownership and incident response.

**Exit:** release checklist completed with accountable owners.

## Ongoing
- Dependency and secret scanning.
- Access reviews and credential rotation.
- Reliability, accessibility, and performance testing.
- Periodic threat modeling and incident exercises.

No phase is complete merely because a document, workflow, or configuration exists. Completion requires evidence from the relevant tests, reviews, and operational checks.
