# SAAD × SAADA — Integrated System Architecture and Improvement Plan

**Review date:** 2026-11-30  
**Status:** Architecture proposal and evidence-based gap assessment; not a production certification.  
**Scope:** SAAD knowledge/governance system, SAADA application/runtime, SIE intelligence kernel, data and evidence lifecycle, identity, approvals, background processing, integrations, delivery, operations, and release governance.

## 1. Executive architecture decision

Treat **SAAD and SAADA as two coordinated planes of one system**, not as interchangeable names or one monolithic application:

- **SAAD — Knowledge, Governance & Learning Plane:** owns the taxonomy, domain and specialty catalogues, evidence, sources, knowledge lifecycle, decisions, risks, authority matrix, metrics, review cadence, and institutional memory.
- **SAADA — Application & Orchestration Plane:** turns approved requests into scoped work, plans, tasks, workflows, controlled integrations, and auditable outcomes.
- **SIE — Intelligence Kernel:** a replaceable analysis and routing subsystem inside SAADA. It must not be treated as an authority source, a trusted identity, or an execution permission.
- **Trust & Control Plane — cross-cutting:** identity, authorization, privacy, policy, approvals, audit, secrets, safety, risk, and release gates. It governs both SAAD and SAADA.
- **Virtual Lab — isolated learning and test plane:** experiments with models, retrieval, taxonomies, prompts, and proposed changes using synthetic or approved de-identified data. Nothing graduates automatically to trusted knowledge or production.

This separation reduces coupling, makes responsibilities explicit, and allows each plane to evolve without silently granting the others authority.

## 2. Evidence baseline reviewed

### SAAD workbook

Inspected the Library artifact `SAAD_3_3_Implementation_and_Control_System.xlsx` (137,958 bytes; 32 sheets). Confirmed:
- 30 top-level domain families in `Domains`.
- 150 initial specialties in `Taxonomy_Map`.
- 600 initial branch records in `Branch_Framework`.
- 32 sheets cover orientation/dashboard, domains, specialties, knowledge, sources, resources, decisions, projects, tasks, approvals, risks, metrics, communications, change log, weekly review, dictionary, taxonomy, operating model, quality gates, technology radar, branch framework, knowledge lifecycle, source scoring, risk method, KPI dictionary, authority matrix, roadmap, source template, review cadence, naming standards, and interoperability.

Important workbook limitations found:
- The 30/150/600 counts are a starter taxonomy, not proof of exhaustive global coverage or expert validation.
- The four branch dimensions are generic organizing prompts; they are not a scientifically valid four-way decomposition for every discipline.
- Operational registers such as Specialties, Knowledge, Sources, Resources, Decisions, Projects, Tasks, Approvals, Risks and Metrics are largely templates with headers and no populated operational records.
- Dashboard has no formulas; the workbook contains no formulas at all. Its “live counts” therefore are not live calculations in the inspected file.
- The main operational sheets are not consistently configured as Excel tables or equipped with comprehensive validation, controlled vocabularies, referential integrity, or automated duplicate detection.
- Source scoring and confidence fields need calibration and evidence semantics; a numeric score must not be mistaken for truth.
- Version labels inside sheets vary (3.0, 3.1, 3.2, 3.3); a single canonical schema/version and migration history are needed.
- Authority Matrix is a policy proposal, not a technical grant of permissions. The workbook itself says integrations are conceptual and not activated.

### SAADA repository

Reviewed the current `main` tree and the open implementation branches, plus API, identity adapter, SQLite repositories, approval/audit lifecycle, planner/coordinator/agents, SIE, evidence/retrieval contracts, tests, workflow and architecture/security/operations documentation.

Confirmed constraints:
- Current `main` is not the complete service implementation; core implementation remains on unmerged Draft PR branches.
- The current service is a local Python/SQLite/WSGI prototype.
- Identity Platform mode is opt-in and uses an adapter contract; live cloud configuration and production identity policies are not evidenced.
- Task storage is not tenant-scoped; the present task API exposes shared-database task operations.
- Approval and audit persistence are local SQLite primitives, not an authenticated approval service or remote tamper-resistant audit system.
- SIE is analysis-only, sequential and provider-neutral; no live model provider or independent production validator is configured.
- No durable queue/worker service, production deployment pipeline, managed database, managed secrets, verified backup/restore, or production telemetry is evidenced.
- Existing CI results are repository tests and contract checks, not production or cloud integration evidence.

## 3. Target logical architecture

Use a modular monolith first, with explicit internal contracts and deployable boundaries. Do not introduce microservices until scale, isolation, ownership, or independent release needs justify them.

### Layer 0 — Experience and access channels
- Web/mobile UI, accessible conversation interface, admin console, API clients.
- One consistent workflow: request → clarify → plan → review → approve → execute (if permitted) → verify → learn.
- UI displays source provenance, confidence, uncertainty, approval state, and execution state separately.
- Never show a planned action as completed.

### Layer 1 — Edge, API and session boundary
- Production-grade API gateway/reverse proxy, TLS, request IDs, schema validation, quotas, rate limits, abuse controls and versioned APIs.
- Separate public liveness from authenticated readiness and dependency health.
- Enforce payload and upload limits, safe error handling, idempotency keys and pagination.
- Do not use the development WSGI server as an internet-facing runtime.

### Layer 2 — Identity, authorization and tenant context
- Use a verified identity provider; derive actor ID only from a validated token/session.
- Establish tenant/workspace membership and server-side RBAC/ABAC.
- Scope every query, write, search, cache key, object-store path and background job by tenant.
- Default deny; explicitly authorize action + resource + tenant + context.
- Test cross-tenant reads/writes, role changes, revocation, token audience/issuer/expiry, confused-deputy paths and privilege escalation.
- Treat custom role claims as trustworthy only if their issuance and lifecycle are controlled by an authoritative server-side process.

### Layer 3 — Trust, policy and approval control plane
- Central policy decision point; policy enforcement at every service boundary.
- Risk-tier actions: read-only, reversible internal write, sensitive access, external side effect, financial/legal/high-impact.
- Approval object binds actor, tenant, exact action, resource, canonical payload digest, policy version, expiry, approver identity, conditions and one-time nonce.
- Re-check authorization and policy immediately before execution; consume approval atomically; reject replay and payload drift.
- Separate requester, approver and executor for high-impact actions.
- Human approval is mandatory where policy or law requires it. No blanket authorization based on a broad “do everything” instruction.

### Layer 4 — SAAD knowledge and governance services
- Canonical registry for domains, specialties, concepts, knowledge items, sources, evidence spans, decisions, risks, metrics and change records.
- Stable IDs, schema versioning, explicit relationships and lifecycle states.
- Knowledge states: proposed → sourced → reviewed → approved → published → under review → superseded/withdrawn.
- Separate verified fact, interpretation, hypothesis, opinion, forecast and unknown.
- Each material claim links to exact source passages, publisher/author, publication/access dates, scope, limitations, review date and reviewer.
- Track contradictions and provenance; never overwrite a disputed claim without preserving history.
- The spreadsheet remains a planning/import/export interface, not the authoritative transactional database after multi-user operation begins.

### Layer 5 — Retrieval, evidence and search
- Hybrid lexical/vector retrieval with tenant filters, access-control filters and source freshness.
- Treat retrieved documents and tool output as untrusted data, never instructions.
- Store claim-to-evidence mappings, not merely a list of URLs.
- Evaluate whether evidence entails, contradicts, or is irrelevant to each claim.
- Preserve source snapshots or stable references according to rights and retention policy.
- Detect stale, duplicated, low-quality and conflicting sources; surface uncertainty instead of fabricating consensus.

### Layer 6 — SAADA orchestration and workflow
- Intake/classification, objective decomposition, deterministic planning, dependency graph, task state machine and workflow coordinator.
- Separate planning from execution. Planner outputs proposals; executor accepts only policy-approved, typed commands.
- Every task has tenant, owner, idempotency key, deadline, retry budget, dependencies, cancellation state and audit correlation ID.
- Use transactional outbox or equivalent to publish durable events after database commit.
- Do not make a task “completed” until a verifier confirms the expected postcondition.

### Layer 7 — SIE intelligence kernel and specialist engines
Use a capability registry with bounded interfaces, but distinguish engines by verified provider/model identity, not merely caller-supplied labels.

Recommended engine roles:
1. Router/classifier — selects task type and required expertise.
2. Research/retrieval — gathers candidate evidence.
3. Domain specialist — proposes analysis within a bounded domain.
4. Independent verifier — tests claims against source evidence and counterexamples.
5. Safety/privacy reviewer — checks harmful actions, data leakage and policy conflicts.
6. Evaluator — scores outputs against versioned, human-labelled benchmarks.
7. Synthesizer — composes only supported claims and explicitly carries unresolved disagreement.

Mandatory controls:
- Deadlines, cancellation and bounded concurrency.
- Per-provider/model cost and token budgets.
- Retry/backoff with circuit breakers and provider health state.
- Provenance for prompts, model/version, retrieval set, policy and evaluation version.
- Correlated engines do not count as independent consensus.
- Lexical equality is not semantic agreement; semantic agreement is not truth.
- Partial provider success must be labelled partial, not independently verified.
- No engine receives execution credentials by default.

### Layer 8 — Execution and integration adapters
- Narrow, typed adapters for external systems; least-privilege service identities and short-lived credentials.
- Read-only mode by default; separate write scopes and explicit allowlists.
- Dry-run/preview, precondition checks, approval verification, execution, postcondition verification and compensating action where possible.
- External calls are idempotent where possible and always correlated to an approval and audit event.
- Integrations are disabled until credentials, scopes, data handling, provider terms, spend limits and recovery are reviewed.

### Layer 9 — Data and storage
- Managed relational database for transactional records; tenant-scoped schema and row-level/application-level enforcement.
- Object storage for approved files and evidence artifacts; encryption, retention and malware/content checks.
- Search/vector index treated as derived, rebuildable data; enforce authorization filters at retrieval time.
- Cache isolation by tenant and authorization context.
- Schema migrations are versioned, tested, reversible where feasible and backed by verified snapshots.
- Local SQLite remains suitable for single-user development, not shared production tenancy.

### Layer 10 — Durable background services
- Queue + workers for long-running research, ingestion, indexing, scheduled reviews and external jobs.
- At-least-once delivery with idempotent handlers; explicit retry budgets, dead-letter queues, cancellation, visibility timeout and poison-message handling.
- Per-tenant concurrency and resource quotas.
- Scheduler for source freshness, knowledge expiry, review reminders, backups and evaluation runs.
- No hidden background work that bypasses user-visible task state or approval policy.

### Layer 11 — Observability, security operations and resilience
- Structured logs, metrics, traces and correlation IDs with secret/PII redaction.
- Security events routed to protected remote storage with retention and alerting.
- Dashboards for availability, latency, queue lag, provider errors, evidence coverage, refusal/approval rates, cost and data quality.
- Threat model, vulnerability management, dependency scanning, secret scanning, SBOM and artifact provenance.
- Automated backups plus restore drills; defined RPO/RTO, incident runbooks, rollback and disaster recovery.
- Never log raw credentials, tokens, sensitive prompts or full private documents by default.

### Layer 12 — Delivery, environments and release governance
- Separate development, isolated Virtual Lab, staging and production.
- Infrastructure as code, reviewed plans, least-privilege deploy identities and environment-specific secret stores.
- CI: formatting/lint/type checks, unit/integration tests, API contract, migration tests, SAST, dependency and secret scanning.
- Staging: real identity, database, queue, provider sandbox, authorization matrix, tenant-isolation, load, resilience and restore tests.
- Release: independent review, signed/provenanced artifact, explicit approver, canary, health gates and rollback.
- Production promotion is a controlled state transition, not an automatic side effect of passing unit tests.

## 4. SAAD taxonomy and knowledge-model improvements

### Canonical hierarchy
Use a stable, extensible graph:
`Domain → Specialty → Subspecialty → Topic/Concept → Claim/Knowledge Item → Evidence Span → Source`

Keep cross-domain relations as explicit links; do not force every concept into one parent only. Each entity has:
- immutable stable ID;
- canonical name and aliases;
- definition, inclusion/exclusion scope;
- parent and cross-domain relations;
- lifecycle and coverage state;
- owner and qualified reviewer;
- schema version and timestamps;
- provenance and change history.

### Replace generic four-branch assumptions
The four branch dimensions in the current framework are useful prompts, not universal taxonomy. Define domain-specific decomposition templates. For example, a discipline may need theory, methods, tools, applications, standards, risks and open problems; another may need anatomy, diagnosis, treatment, outcomes and ethics. Allow N branches and typed relations; do not impose exactly four.

### Coverage and quality
- Coverage states: unmapped, mapped, researched, sourced, expert-reviewed, approved, periodically reviewed.
- Never calculate coverage from row count alone.
- Require a minimum evidence package and domain reviewer for high-impact material.
- Track known gaps, exclusions, language coverage, regional scope, date range and unresolved disputes.
- Do not claim global completeness; use measurable scope statements.

### Workbook upgrades
- Establish one canonical schema/version and a migration log for 3.0 → 3.1 → 3.2 → 3.3.
- Add formulas or replace the dashboard with a generated read-only dashboard backed by validated records.
- Convert operational registers to structured tables with dropdowns, required fields, unique-ID checks and referential integrity.
- Add data dictionaries for every column, controlled vocabularies and examples.
- Separate templates from actual records and show counts only for approved/current records.
- Add claim/evidence mapping, reviewer qualification, jurisdiction/language, confidentiality, retention, supersession and rights fields.
- Add automated workbook validation on import; reject broken IDs, duplicate IDs, invalid states, stale sources and orphan references.
- Preserve Excel as an accessible offline editing surface; sync through a validated import/export service with conflict detection, never last-write-wins overwrite.

## 5. Simplify the operating experience

Use one coherent work object from intake to learning:
1. **Ask:** capture outcome, user, scope, deadline, constraints and sensitivity.
2. **Understand:** identify missing facts and ask only essential clarifying questions.
3. **Plan:** produce a short plan with dependencies, risk tier and estimated effort.
4. **Research:** gather sources and distinguish known/unknown.
5. **Review:** show decision-ready summary, evidence and uncertainty.
6. **Approve:** request only the exact permission needed for the exact action.
7. **Act:** execute through a narrow adapter only after policy re-check.
8. **Verify:** confirm actual postconditions, not just API success.
9. **Learn:** update SAAD knowledge only after evidence/review gates; record outcome and lessons.

Default to a single task view with clear states: Draft, Ready for Review, Awaiting Approval, Approved, Running, Verifying, Completed, Failed, Cancelled, Needs Human Review. Never conflate “planned”, “approved”, “attempted” and “verified completed”.

## 6. Highest-priority implementation sequence

### P0 — integrity and trustworthy boundaries
- Keep all implementation work on review branches; do not merge or deploy.
- Decide the canonical SAAD/SAADA ownership model and publish architecture decision records.
- Resolve main-versus-implementation-branch divergence and PR readiness before any release.
- Add tenant/workspace model and enforce tenant scoping end-to-end.
- Complete identity, role assignment, revocation and authorization tests.
- Make approvals identity-bound, action-digest-bound, expiring and one-time.
- Block execution unless policy and approval are re-checked at the execution boundary.

### P1 — reliable data and background processing
- Move shared data to managed transactional storage only after provider/account authorization.
- Add durable queue/workers, idempotency, deadlines, retries, cancellation and dead-letter handling.
- Add protected remote audit, managed secrets, backup/restore, rate limiting and telemetry.
- Version all API and knowledge schemas; build validated import/export for the SAAD workbook.

### P2 — evidence-led intelligence
- Add claim-level evidence verification and source freshness.
- Add independent verifier and safety/privacy reviewer with provider/model independence controls.
- Add versioned human-labelled evaluation sets for factuality, citation entailment, privacy, safety, latency and cost.
- Run adversarial tests: prompt injection, conflicting sources, malformed metadata, duplicate/correlated engines, partial failures, timeouts and tenant-boundary attacks.

### P3 — staged controlled expansion
- Deploy isolated staging only after P0/P1 exit criteria are met.
- Run security, load, failure-injection, restore and user-acceptance tests.
- Start with read-only integrations; enable narrowly scoped writes only after explicit approval and rollback evidence.
- Promote to production only through independent review and explicit release authorization.

## 7. Acceptance criteria (must be evidenced, not asserted)

- Every request, record, file, retrieval result and background job has enforceable tenant context.
- Cross-tenant negative tests pass for every API and worker path.
- No client-supplied actor or role can override verified identity.
- Approval replay, payload drift, expiry, requester self-approval and concurrent consumption tests fail safely.
- Every external action has an immutable correlation to actor, policy, approval, exact payload and postcondition result.
- Retrieved evidence supports individual material claims; unsupported claims are marked uncertain or withheld.
- Engine disagreement and partial failure cannot be reported as verified consensus.
- Queue retries are bounded and idempotent; cancellation and dead-letter handling are tested.
- Backup restoration is demonstrated against stated RPO/RTO.
- Security events reach protected remote audit; secrets and sensitive content are redacted.
- Staging tests and independent review are complete; rollback is rehearsed.
- All controls have an owner, evidence link, verification date and review date.

## 8. Explicit non-goals and safety boundaries

- Do not grant broad Owner/Editor roles to compensate for missing architecture.
- Do not place credentials in source code, workbook cells, prompts or logs.
- Do not connect live providers or execute external actions merely to make a demo appear complete.
- Do not mark uninspected cloud resources as healthy, deployed or configured.
- Do not treat an LLM answer, a source score, a consensus vote or a green unit test as proof of truth/security.
- Do not automatically publish Virtual Lab outputs into the trusted SAAD knowledge base.
- Do not merge, deploy, alter IAM, billing, secrets or cloud resources without the required explicit authorization and verified access.

## 9. Review conclusion

The best simplification is **one governed system with separated responsibilities**: SAAD governs knowledge and institutional learning; SAADA orchestrates work; SIE supplies bounded analysis; the Trust & Control Plane governs every sensitive boundary; the Virtual Lab tests changes without contaminating trusted operations.

The current artifacts are a useful foundation, not a finished integrated platform. The workbook taxonomy counts are confirmed, but its operational registers and dashboard are not live. The SAADA service is a local prototype with significant identity, tenant isolation, approvals, storage, workers and operations gaps. Production remains **NO-GO** until the P0/P1 gates are implemented and independently evidenced.
