# SAADA — Architecture

## Current implementation

SAADA is a local Python prototype organized into small, deterministic modules:

1. **Core:** status metadata with no external I/O.
2. **Domain:** task lifecycle, prioritization, dependency planning, and a coordinator that plans but does not execute.
3. **Policy:** fail-closed allowlist for explicitly named local actions.
4. **Local persistence:** SQLite task repository plus a separate SQLite security repository for approval lifecycle records and audit events.
5. **HTTP edge:** a standard-library WSGI application exposing public health and shared-token-protected task routes.
6. **Quality controls:** unit/integration tests and GitHub Actions checks.

The HTTP edge currently supports `GET /health`, `GET/POST /v1/tasks`, `GET /v1/tasks/{task_id}`, and `POST /v1/tasks/{task_id}/transitions`.

## Security boundaries and limitations

- The bearer token is shared; it is not a user identity provider and does not provide roles, tenant isolation, or per-resource authorization.
- Approval records can be persisted locally, but the repository methods are not exposed as approval HTTP endpoints. A caller-supplied actor ID must never be treated as authenticated identity.
- Audit events are append-only through SQLite triggers in the normal application database. A privileged process or database administrator can still alter the database file or schema.
- Local SQLite files do not provide managed encryption, remote replication, backups, restore drills, or tamper-evident audit integrity.
- The development WSGI server is loopback-bound by default and is not an internet-facing production server.
- No cloud provider integration, deployment, external action executor, or persistent background worker is configured.

## Target logical layers

1. **Experience:** accessible web/mobile interface and user workflow.
2. **Identity and API:** authoritative identity provider, server-side authorization, request validation, quotas, and versioned contracts.
3. **Orchestration:** objective intake, deterministic planning, task lifecycle, and explicit approval checkpoints.
4. **Specialist modules:** isolated capabilities behind narrow interfaces and least-privilege adapters.
5. **Data:** managed storage, migrations, encryption, backups, retention, and recovery.
6. **Integrations:** external providers using short-lived credentials and scoped identities.
7. **Operations:** telemetry, protected audit, CI/CD, incident response, and rollback.

## Production gates

Production use requires a selected identity provider, per-user authorization, trusted identity-bound approvals, remote protected audit, managed secrets and storage, backups and recovery testing, rate limiting, observability, threat modeling, independent security review, and a staged deployment plan. A green unit-test workflow alone does not satisfy these gates.


## Intelligence engine kernel

The first SAADA Intelligence Engine (SIE) is implemented in `src/saada/engine.py`. It provides provider-neutral capability routing, deterministic engine selection, bounded request/response contracts, failure isolation, and disagreement detection. It is analysis-only and does not execute tools or external actions. No live model provider or credential is configured. See `docs/intelligence-engine.md` for the contract, research references, tests, and remaining integration gates.
