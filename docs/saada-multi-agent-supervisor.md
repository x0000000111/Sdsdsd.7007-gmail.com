# SAADA deterministic multi-agent supervisor

Status: IMPLEMENTED AS LOCAL DETERMINISTIC CODE — not a hosted agent service, not a persistent background process, and not an authorization to deploy.

## Purpose

Coordinate specialist agents that inspect an explicitly supplied evidence snapshot and return one conservative report. The first implementation favors deterministic, reviewable checks over opaque autonomous decisions.

## Agents

| Agent | Responsibility | Authority |
|---|---|---|
| Repository Scout | Checks supplied repository file inventory | Read-only evidence review |
| Security Auditor | Checks identity, membership, non-owner RLS, tenant isolation, and audit atomicity evidence | Can block; cannot waive a gate |
| Cost & Permission Guard | Rejects external writes, billable actions, and unknown action classes | Fail-closed action classification |
| Membership Lifecycle Auditor | Checks role boundaries, revocation freshness, audit, and admin separation | Can block; cannot waive a gate |
| Privacy Auditor | Checks telemetry, metric-label privacy, retention, and secret-scan evidence | Can block; cannot waive a gate |
| Recovery Auditor | Checks restore, integrity, measured RPO/RTO, and rollback evidence | Can block; cannot waive a gate |
| Dependency Auditor | Checks supplied dependency pinning and supply-chain evidence | Can block; cannot waive a gate |
| Evidence Provenance Auditor | Checks one traceability record per required control | Metadata validation only |
| Release Gate + Report Consistency | Validates complete reports and aggregates findings | Never authorizes deployment |

## Local interface

After installing the project in a local environment:

    from saada.agents import SAADAMultiAgentSupervisor

    supervisor = SAADAMultiAgentSupervisor()
    report = supervisor.review({
        "files_present": ["contracts/openapi.yaml"],
        "proposed_actions": [{"class": "local_static"}],
    })
    print(report)

The report is JSON-serializable. Evidence must be supplied by the caller; the agents do not fetch GitHub data or infer that an unprovided check passed. Missing security evidence is treated as a blocker.

## Safety properties

- Python standard library only.
- No network, credentials, database, subprocess, or filesystem access.
- No code execution from evidence fields.
- No cloud, GitHub, IAM, billing, deployment, or third-party side effects.
- Unknown or malformed action classes are rejected.
- Even a clean report returns ELIGIBLE_FOR_HUMAN_REVIEW, never deployment authorization.
- The supervisor runs only when explicitly invoked; it does not continue after the process or chat ends.

## Tests

    python3 -m unittest tests.test_agents

These are authored unit tests. They have not been executed in this work session. A successful unit test run would validate only this deterministic coordinator, not production SAADA readiness.

## Next agent capabilities

Potential future improvements, each requiring a separately reviewed evidence contract:
1. A trusted local artifact collector that recomputes artifact hashes and validates signed attestations.
2. A static API/OpenAPI reconciler that reads repository files only after an explicit local invocation.
3. A trusted local artifact collector that recomputes artifact hashes and validates signed attestations.
4. A static API/OpenAPI reconciler that reads repository files only after an explicit local invocation.

Do not add autonomous tool execution, scheduled agents, paid compute, CI runners, or external write capabilities under the current zero-fee/read-only policy.

## Current release decision

**NO-GO** until actual identity, membership, non-owner RLS, cross-tenant isolation, transactional audit, integration, concurrency, and restore evidence is recorded and independently reviewed.


## Expanded specialist team

The eight deterministic specialists are:

- **Repository Scout:** checks a caller-supplied required-file inventory.
- **Security Auditor:** checks identity, membership, non-owner RLS, cross-tenant isolation, and audit atomicity evidence.
- **Cost & Permission Guard:** blocks unknown, billable, or externally mutating action classes.
- **Membership Lifecycle Auditor:** checks self-promotion denial, client-role rejection, revocation freshness, membership-change audit, and admin/runtime separation.
- **Privacy Auditor:** checks telemetry redaction, metric-label privacy, retention review, and secret-scan evidence.
- **Recovery Auditor:** requires isolated restore, integrity checks, measured RPO/RTO, and rollback rehearsal.
- **Dependency Auditor:** requires pinning, vulnerability review, build provenance, and license review; it performs no network scans.
- **Evidence Provenance Auditor:** checks traceability metadata for all 22 control records and rejects missing, malformed, unasserted, or duplicate records.

The **Improvement Planner** converts findings into a priority-sorted backlog. Every item is marked `not_executed_requires_review`.

The action guard also rejects malformed action collections and non-string action classes rather than raising an unhandled type error.

## Evidence discipline

A Boolean evidence flag is only an input assertion, not independently verified proof. In production integration, the caller must populate evidence from trusted test artifacts and signed/traceable reports. Never populate a security gate with `true` merely because a design document exists. The system intentionally does not accept document presence as proof that a runtime drill passed.


## Command-line review

The optional stdin-only entry point is `scripts/saada_agent_review.py`:

    printf '%s' '{"proposed_actions":[{"class":"local_static"}]}' | python3 scripts/saada_agent_review.py

It reads one JSON object from standard input and prints one JSON report to standard output. Exit code 0 means eligible for human review; exit code 1 means NO-GO; exit code 2 means invalid input. It does not read files or access external services.


## Evidence provenance gate

An eighth specialist, **Evidence Provenance Auditor**, requires traceability records for 22 security, membership, privacy, recovery, and supply-chain controls. Each record must identify the control, report a passing status, include a 64-character SHA-256 artifact digest, name its source, and identify a verifier. Missing, malformed, or incomplete records block release.

Required record shape:

    {
      "control": "identity_verification_tested",
      "status": "passed",
      "artifact_sha256": "<64 hexadecimal characters>",
      "source": "immutable test report or review artifact",
      "verifier": "independent reviewer"
    }

Important limitation: the current implementation validates record structure and digest format only. It does not retrieve the artifact, recompute its digest, verify a signature, or establish that the verifier is independent. These fields are traceability metadata, not cryptographic proof. Exactly one record is allowed per control, the corresponding Boolean assertion must also be true, and duplicate records block even if one claims success. A future trusted evidence collector must fetch immutable artifacts and verify their hashes/signatures before populating the report.

A complete set of caller-supplied flags and provenance-shaped records can only produce `ELIGIBLE_FOR_HUMAN_REVIEW`; deployment remains unauthorized.


## Cross-report consistency gate

src/saada/report_consistency.py validates the eight serialized specialist reports before the supervisor returns its final release decision. It rejects malformed collections, unknown identities, duplicate agents, missing specialist reports, duplicate finding codes, malformed severities, and findings that claim another agent's identity. It never removes or downgrades a finding. Any structural error, blocker, or review finding yields NO_GO; even a clean complete report set is only ELIGIBLE_FOR_HUMAN_REVIEW. Deployment remains unauthorized.

Unit tests: python3 -m unittest tests.test_report_consistency.

## Offline dependency inventory

src/saada/dependency_inventory.py accepts caller-supplied requirements-style text and inventories exact name==version pins. It rejects unpinned/ranged requirements, duplicate normalized package names, options/includes/editable installs, VCS references, and direct URLs. It does not read the filesystem, install packages, contact package indexes, run vulnerability scans, or inspect license metadata. It is deliberately a narrow parser and must not be treated as a complete parser for Poetry, uv, Pipenv, or arbitrary PEP 508 files.

Unit tests: python3 -m unittest tests.test_dependency_inventory.

The new modules and tests are authored but have not been executed in this work session. No CI workflow or paid runner was started.
