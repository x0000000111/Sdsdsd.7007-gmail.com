# SAADA deterministic multi-agent supervisor

Status: IMPLEMENTED AS LOCAL DETERMINISTIC CODE — not a hosted agent service, not a persistent background process, and not an authorization to deploy.

## Purpose

Coordinate specialist agents that inspect an explicitly supplied evidence snapshot and return one conservative report. The first implementation favors deterministic, reviewable checks over opaque autonomous decisions.

## Agents

| Agent | Responsibility | Authority |
|---|---|---|
| Repository Scout | Checks supplied inventory for required contract, API, membership, migration, and repository files | Read-only evidence review |
| Security Auditor | Requires explicit positive evidence for token verification, authoritative membership integration, non-owner RLS tests, cross-tenant denial, and audit atomicity | Can block; cannot waive a gate |
| Cost & Permission Guard | Rejects external writes, deployment, cloud provisioning, IAM/billing changes, DB writes, migration execution, hosted CI, schedules, and unknown action classes | Fail-closed action classification |
| Release Gate | Aggregates specialist findings and emits NO_GO or ELIGIBLE_FOR_HUMAN_REVIEW | Never authorizes deployment |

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

Potential later specialists, each requiring separately reviewed evidence contracts:
1. API/OpenAPI contract reconciler.
2. Identity-token freshness and revocation reviewer.
3. Tenant membership lifecycle reviewer.
4. PostgreSQL migration and RLS reviewer.
5. Idempotency/concurrency test planner.
6. Backup/restore evidence reviewer.
7. Privacy and telemetry minimization reviewer.
8. Dependency and supply-chain reviewer.

Do not add autonomous tool execution, scheduled agents, paid compute, CI runners, or external write capabilities under the current zero-fee/read-only policy.

## Current release decision

**NO-GO** until actual identity, membership, non-owner RLS, cross-tenant isolation, transactional audit, integration, concurrency, and restore evidence is recorded and independently reviewed.
