# SAADA SSI — Hybrid Sovereign Infrastructure Reference Standard

**Document status:** Reference architecture and governance baseline  
**Revision date:** 2026-12-06  
**Repository branch:** `feat/saada-bootstrap-config-20261206`  
**Implementation status:** Partially represented in repository templates and CI; not deployed to a live cloud environment.

## 1. Purpose

This document records the reusable SAADA SSI reference model for projects that need a hybrid operating design: locally controlled workloads and data, with an optional separately governed cloud environment. It is a design and governance standard, not evidence that sovereignty, isolation, continuous monitoring, or deployment has already been achieved.

## 2. Non-negotiable principles

1. **Local-first data control:** user data remains local by default. No automatic upload, synchronization, telemetry export, or third-party transfer.
2. **Read-only external integrations by default:** external systems may be inspected only within explicitly granted read permissions.
3. **Zero-cost guardrail:** do not create resources, enable paid services, activate billing, or run potentially chargeable workloads. Verify pricing and billing state before any future proposal; never promise zero cost based only on templates.
4. **Hybrid separation:** local and cloud environments are separate trust zones. No implicit peering, VPN, tunnel, shared credentials, or replication.
5. **Least privilege:** use narrowly scoped identities, short-lived credentials where supported, and separate read-only inspection identities from any deployment identity.
6. **Human approval for material changes:** no infrastructure apply, IAM mutation, billing/API enablement, public endpoint, data movement, or external side effect without a specific approval for the exact proposed change.
7. **Evidence-based status:** distinguish design, code, CI validation, provider validation, plan review, deployment, and live security verification.

## 3. Standard architecture layers

### A. Local control plane
- Local source-of-truth configuration and encrypted backups.
- Local audit collection and restricted access to logs.
- Offline-capable validation where toolchains and provider packages are already available.
- No assumption of access to a user's phone, desktop, or local network unless an authorized connector actually provides it.

### B. Cloud boundary
- Separate cloud project and explicitly named environment.
- Custom VPC and subnet definitions with restrictive ingress/egress defaults.
- No public IPs, NAT, peering, VPN, forwarding rules, or workloads by default.
- Review project-level and organization-level controls separately; VPC firewall rules alone do not establish total project isolation.
- Private Google API access and service endpoints remain disabled unless a documented requirement and approved exception exist.

### C. Infrastructure as Code
- OpenTofu configuration is version-controlled and reviewed.
- Pin and review OpenTofu/provider versions.
- Keep state, plans, credentials, keys, and sensitive outputs out of public source control.
- Protect state with encryption, access restrictions, locking, and tested backups before using a remote backend.
- Use lifecycle protections as safeguards, not as substitutes for IAM controls or independent backups.

### D. CI validation
- On push and pull request: formatting, static policy tests, unit tests, and dependency auditing.
- CI credentials should be absent for ordinary source validation.
- Do not run `apply` in CI.
- Provider initialization/validation and plans may require downloads, credentials, or network access; treat those as separate controlled stages and evaluate cost and data exposure first.

### E. Drift review
- A scheduled read-only inventory/plan may be added only after a dedicated least-privilege identity and secure state strategy are configured.
- Record scan start/end times, target project/environment, tool/provider versions, state serial, commit SHA, and result.
- Produce a drift report and proposed plan; do not auto-remediate.
- Treat unknown or destructive drift as an alert requiring investigation.
- Do not describe drift detection as active until a schedule has run successfully against a real target.

### F. Approval and deployment gate
- Require a human review of the exact plan artifact and its hash.
- Approval must identify the target project, commit, plan hash, scope, expected cost, rollback strategy, and expiry.
- Any change to IAM, billing, external connectivity, public exposure, workloads, or data movement requires separate explicit authorization.
- Deployment must be a distinct, logged action. Record the actor, approver, start/end time, result, and post-deployment verification.

## 4. Audit event schema

Every auditable operation should record:
- Unique event ID and correlation/run ID.
- UTC start and end timestamps, with duration.
- Actor/service identity and authorization context (never log secrets or tokens).
- Repository, branch, commit SHA, workflow/run/job IDs.
- Target environment/project and scope.
- Toolchain and provider versions.
- Operation type: inspect, format, test, audit, plan, approve, apply, verify, rollback.
- Input/configuration fingerprints and plan hash where applicable.
- Exit status, result, warnings, errors, and evidence references.
- Approval reference for sensitive actions.
- Before/after state references and rollback reference where applicable.

Logs should be append-only or tamper-evident, access-controlled, time-synchronized, encrypted in transit and at rest, and periodically tested for restore/readability. A Git commit history alone is not a complete immutable audit system.

## 5. Standard lifecycle and gates

1. **Design:** document requirements, data classification, trust boundaries, costs, and threat model.
2. **Review:** inspect source, dependency provenance, policy coverage, and secrets exposure.
3. **Static validation:** format, unit tests, policy tests, dependency audit.
4. **Provider validation:** initialize and validate only in a controlled environment.
5. **Plan:** generate a plan without applying; protect the plan as sensitive.
6. **Approval:** review exact plan and approve or reject.
7. **Apply:** only after specific authorization; never infer approval from a previous general consent.
8. **Verify:** inspect actual resources and effective network/security policies.
9. **Monitor:** schedule read-only drift checks only after real target and identity are configured.
10. **Archive:** retain logs, plan metadata, approvals, results, and rollback evidence according to retention policy.

## 6. Current implementation evidence and gaps (2026-12-06)

**Present in the repository:**
- GCP network IaC baseline files under `infra/gcp`.
- Governance document `docs/saada-ssi-iac.md`.
- GitHub Actions workflow `.github/workflows/saada-ci.yml`, triggered by pushes, pull requests to main, and manual dispatch.
- CI source tests and dependency audits. Run #217 completed successfully with 75 tests and 12 subtests passing; both dependency audits reported no known vulnerabilities.
- Timestamped activity log at `docs/audit/SAADA-SSI-activity-log-2026-12-06.md`.

**Not established or not implemented in this repository snapshot:**
- Live GCP project/network deployment.
- OpenTofu provider `init`, `validate`, or live `plan`.
- Scheduled cloud drift detection.
- Read-only GCP inventory identity and secure remote state backend.
- Human approval environment/ruleset connected to a deployment job.
- Append-only/tamper-evident centralized audit storage.
- Live port scan, penetration test, or post-deployment verification.
- Jenkins integration or continuous 24/7 monitoring.

GitHub Actions currently validates repository changes; it does not by itself provide always-on monitoring. Run #219 validates the audit-log update and is recorded separately in GitHub Actions.

## 7. Acceptance criteria for claiming operational readiness

Do not label the system continuously monitored, deployed, fully isolated, or sovereign until evidence demonstrates:
- a real target environment and approved ownership;
- a least-privilege read-only scan identity;
- a secure and recoverable state backend;
- an active scheduled scan with successful execution history;
- reviewed effective routes, firewall policies, IAM, endpoints, and external connectivity;
- an approval-gated deployment workflow that cannot bypass approval;
- tamper-evident audit retention and tested retrieval;
- verified cost controls and no unapproved billing or resource creation;
- documented incident response and rollback tests.

## 8. Change control

This standard is a baseline for future project designs. Project-specific deviations must be documented with rationale, owner, risk, compensating controls, approval, and expiry. Updating this document does not itself deploy or alter any infrastructure.


## 9. Cumulative learning and controlled reuse

SAADA SSI projects should improve through evidence-backed reuse of prior experience, without copying unverified assumptions or carrying forward old weaknesses.

### Learning loop
1. **Capture:** collect relevant test results, incidents, near misses, drift findings, security reviews, cost observations, and operator feedback.
2. **Classify:** label each item by environment, component, severity, confidence, date, and whether it is verified or only suspected.
3. **Extract:** convert verified findings into a concise lesson: context, root cause, impact, corrective action, and prevention test.
4. **Generalize:** identify which controls apply to all projects and which are environment-specific. Do not transfer secrets, personal data, credentials, or unnecessary operational details.
5. **Review:** require technical review for security-sensitive lessons and an owner for each proposed standard change.
6. **Test:** encode reusable lessons as policy tests, CI checks, runbooks, threat-model updates, or configuration defaults where appropriate.
7. **Adopt:** version the standard, record the source evidence and approval, and roll changes out incrementally.
8. **Measure:** compare subsequent test results, incidents, drift, and cost outcomes to confirm that the lesson actually improved the system.
9. **Retire:** mark obsolete lessons and controls as superseded, preserving their history and rationale rather than silently deleting them.

### Reuse safeguards
- Never treat an earlier success as proof that a new environment is safe.
- Revalidate assumptions against the target project's topology, IAM, policies, provider versions, data classification, and cost model.
- Prefer reusable tests and documented decision records over blindly copying infrastructure.
- Preserve failed experiments as learning evidence, but do not promote unsafe configurations into templates.
- Keep a traceable chain from lesson → proposed control → test → approval → adoption → measured outcome.
- Changes to deployment, identity, network exposure, billing, or data movement remain subject to specific human approval.

### Minimum lesson record
Each durable lesson should contain: lesson ID; observed date (UTC); affected project/environment; evidence references; verified status and confidence; impact/severity; root cause or uncertainty; recommendation; proposed preventive test; owner/reviewer; approval status; adoption commit; and follow-up measurement date/result.

The cumulative-learning process improves the reference model; it does not authorize background execution, external synchronization, automatic remediation, or deployment.
