# SAAD × SAADA — Integrated System Portfolio and Control Register

**Version:** 1.0 proposal  
**Review date:** 2026-11-30  
**Status:** Architecture inventory and implementation baseline; not proof that all modules are implemented or deployed.

## 1. System map

| Plane / system | Primary responsibility | Owns | Must not own |
|---|---|---|---|
| SAAD Knowledge & Governance | Institutional knowledge and governance | Taxonomy, sources, evidence, decisions, risk, metrics, review history | Runtime credentials or autonomous execution |
| SAADA Application & Orchestration | Turn approved requests into managed work | Intake, plans, tasks, workflow, status, integrations | Independent policy authority |
| SIE Intelligence Kernel | Bounded analysis and model routing | Engine contracts, synthesis, evaluation hooks | Trusted identity, approvals, execution secrets |
| Trust & Control | Cross-cutting assurance | Identity, authorization, policy, approvals, audit, privacy, safety | Product-specific business logic |
| Virtual Lab | Isolated learning and testing | Synthetic data, experiments, benchmarks, candidate changes | Direct write access to trusted production |
| CORE | Stable, approved operational baseline | Versioned, monitored, supported capabilities | Experimental features |
| R&D | Research and design | Hypotheses, prototypes, evaluation and technical options | Unreviewed production authority |
| EXPERIMENT / TEST | Controlled validation | Test fixtures, simulations, failure injection, test evidence | Live national or production systems |

## 2. Portfolio inventory

The following catalogue is a target register. Status is intentionally conservative: “design” or “proposed” means not confirmed as a deployed capability.

| ID | System / capability | Plane | Required control | Current evidence status |
|---|---|---|---|---|
| SYS-001 | User experience and access channels | SAADA | Authentication, accessibility, session security | Prototype/design evidence only |
| SYS-002 | API and request boundary | SAADA | Schema validation, quotas, rate limits, versioning | Local prototype; not production edge |
| SYS-003 | Identity and tenant context | Trust & Control | Verified identity, tenant isolation, revocation | Adapter code exists; live configuration and isolation not evidenced |
| SYS-004 | Authorization and policy engine | Trust & Control | Default deny, server-side RBAC/ABAC | Partial policy primitives; complete enforcement not evidenced |
| SYS-005 | Approval service | Trust & Control | Identity-bound, exact-action, expiring, one-time approval | Local persistence primitives; authenticated approval workflow not evidenced |
| SYS-006 | Audit and evidence trail | Trust & Control / SAAD | Protected remote sink, retention, alerting | Local SQLite audit only |
| SYS-007 | SAAD taxonomy and knowledge registry | SAAD | Stable IDs, schema, lifecycle, provenance | Workbook foundation; starter taxonomy only |
| SYS-008 | Sources and claim-evidence mapping | SAAD / SIE | Provenance, freshness, entailment verification | Initial evidence contracts; full semantic validation not evidenced |
| SYS-009 | Retrieval and search | SAAD / SIE | Tenant filters, ACL-aware retrieval, freshness | Adapter contract; independent production retrieval not evidenced |
| SYS-010 | Workflow and task orchestration | SAADA | Tenant scope, state integrity, idempotency, cancellation | Local prototype and planner; durable orchestration not evidenced |
| SYS-011 | Specialist engines and synthesis | SIE | Provider identity, deadlines, cost limits, disagreement handling | Analysis-only kernel; live provider operations not evidenced |
| SYS-012 | External integration adapters | SAADA | Narrow scopes, approvals, dry-run, postcondition verification | No trusted production execution gateway evidenced |
| SYS-013 | Transactional data store | SAADA / SAAD | Managed storage, migrations, tenant isolation | Local SQLite |
| SYS-014 | Object and document storage | SAAD | Encryption, retention, malware checks, ACLs | Not evidenced as production service |
| SYS-015 | Durable queues and workers | SAADA | Idempotency, bounded retries, DLQ, cancellation | Not evidenced |
| SYS-016 | Scheduler and review automation | SAAD / SAADA | Explicit owners, auditable schedules, pause controls | Not evidenced |
| SYS-017 | Observability and security operations | Trust & Control | Redaction, protected logs, alerting, traces | Production telemetry not evidenced |
| SYS-018 | Backup and disaster recovery | Shared | Tested restore, RTO/RPO, independent evidence | Not evidenced |
| SYS-019 | CI/CD and release management | Shared | Reviewed artifacts, staging, approvals, rollback | Repository CI only; no production pipeline evidenced |
| SYS-020 | CORE baseline | Shared | Version pinning, change control, support | Governance concept; release baseline not certified |
| SYS-021 | R&D workspace | Virtual Lab | Synthetic/de-identified data, experiment registry | Target capability |
| SYS-022 | Experiment and test environment | Virtual Lab | Isolation, test authorization, no production secrets | Target capability |
| SYS-023 | National resilience register | SAAD | Public-service scope, classification, legal review | New policy proposal |
| SYS-024 | Balanced deterrence policy framework | SAAD / Trust & Control | Civilian protection, proportionality, de-escalation | New policy proposal |
| SYS-025 | Continuity and recovery planning | SAAD / SAADA | Service owner, RTO/RPO, exercises, restoration evidence | Proposed register and workflow |
| SYS-026 | Crisis governance and public communications | Trust & Control | Lawful authority, fact-checking, audit, accessibility | Proposed governance model |

## 3. Required lifecycle for every module

Every system, service, dataset, model, integration, and policy must have:
- stable identifier and canonical name;
- accountable owner and technical custodian;
- purpose, scope-in, scope-out, and users;
- data classification, jurisdiction, retention, and lawful basis;
- dependencies and failure modes;
- identity, authorization, and approval requirements;
- security and privacy threat assessment;
- SLO/SLA and recovery objectives where applicable;
- source code or configuration location and version;
- tests, evidence, reviewer, and last verification date;
- operational status and known limitations;
- change history, rollback, and decommission plan.

Use lifecycle states: **Proposed → Designed → Implemented → Tested → Independently Reviewed → Approved → Staged → Production → Deprecated → Retired**. A state change requires evidence and an authorized owner. “Implemented” must never be inferred from a document or issue alone.

## 4. Environment separation

| Environment | Purpose | Data | Credentials | Promotion rule |
|---|---|---|---|---|
| Development | Build and unit test | Synthetic or approved test data | Short-lived, least privilege | CI evidence |
| Virtual Lab | Experiment and compare alternatives | Synthetic/de-identified only | Isolated test identities | Human-reviewed evidence package |
| Staging | Production-like verification | Masked data or approved fixtures | Separate staging secrets | Security, restore, load, acceptance gates |
| Production | Approved user service | Classified under policy | Managed secrets and controlled identities | Independent approval and rollback readiness |

No environment may silently inherit production credentials. Lab results do not automatically enter SAAD approved knowledge or CORE.

## 5. Control gates

### Gate 0 — Scope and ownership
- Named sponsor, owner, users, jurisdiction and lawful purpose.
- Defined exclusions and risk tier.
- Data inventory and classification.

### Gate 1 — Architecture and threat review
- Data-flow and trust-boundary diagrams.
- Threat model and abuse cases.
- Privacy and human-rights impact assessment.
- Dependency and supplier assessment.

### Gate 2 — Implementation integrity
- Reviewed code and configuration.
- Unit, integration, contract and migration tests.
- Static analysis, dependency and secret scans.
- Reproducible build and artifact provenance.

### Gate 3 — Operational assurance
- Tenant-isolation and authorization tests.
- Backup restore and incident exercises.
- Monitoring, alerting, on-call and runbooks.
- Capacity, cost and failure-mode tests.

### Gate 4 — Independent release approval
- Independent security and legal review.
- Service-owner acceptance.
- Explicit release authorization.
- Canary, rollback and post-release verification.

## 6. Priority backlog

### P0 — Do not cross trust boundaries prematurely
1. Define authoritative identity and tenant model.
2. Enforce tenant scoping on every API, repository, retrieval, cache and worker.
3. Bind approvals to verified actor, tenant, action, resource, payload digest, expiry and one-time use.
4. Add a trusted execution boundary; keep external actions disabled until approved.
5. Separate requester, approver and executor for high-impact actions.
6. Add protected audit and secret-redaction requirements.
7. Resolve branch and PR dependencies; require independent review before merge.

### P1 — Make the system durable
1. Choose managed transactional storage only after account and data-governance approval.
2. Add queue, workers, retries, idempotency, cancellation and dead-letter handling.
3. Add backup/restore drills, RTO/RPO, telemetry and incident response.
4. Establish canonical schemas and validated SAAD workbook import/export.
5. Establish versioned release artifacts and isolated staging.

### P2 — Make intelligence evidence-led
1. Add claim-level evidence entailment and contradiction checks.
2. Verify real provider/model independence rather than trusting engine labels.
3. Add deadlines, cancellation, cost budgets and partial-result semantics.
4. Create human-labelled evaluation suites for factuality, safety, privacy, latency and cost.
5. Test prompt injection, stale sources, malformed evidence, correlated engines and tenant-boundary failures.

### P3 — Controlled expansion
1. Add approved read-only integrations.
2. Validate national resilience indicators using lawful, public or authorized data.
3. Exercise continuity and recovery plans with service owners.
4. Consider narrowly scoped write integrations only after approval, dry-run and postcondition verification.
5. Promote only through independent release gates.

## 7. Stop conditions

Stop a rollout and return to review if:
- actor identity, tenant, or authorization cannot be verified;
- approval is missing, expired, replayed, or does not match the exact action;
- evidence is stale, contradictory, or insufficient for the claim;
- sensitive data is exposed to an unapproved model, provider, or environment;
- audit records are unavailable or cannot be correlated;
- backup restoration, rollback, or service ownership is unclear;
- an experiment affects live services or exceeds its written authorization;
- legal, privacy, rights, or civilian-protection review fails.

## 8. Current release assessment

Based on the repository and workbook evidence reviewed on 2026-11-30:
- SAAD 3.3 is a structured workbook foundation, not an integrated transactional knowledge platform.
- SAADA is a local prototype with significant production gaps in identity, tenant isolation, approvals, storage, workers, secrets, audit, backups, observability, and deployment.
- CI success establishes only the checks actually run in the repository.
- No live Google Cloud/IAM/billing/secret/runtime verification is claimed here.
- Production status remains **NO-GO** until P0/P1 requirements are implemented and independently evidenced.

## 9. Change control

This register is a design baseline. Updates require a change record containing the affected system IDs, reason, source evidence, impact, owner, reviewer, approval, version, and rollback/recovery plan. No automatic merge, cloud change, or production promotion is implied.
