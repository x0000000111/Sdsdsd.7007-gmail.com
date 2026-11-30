# SAADA — Initial Architecture

## Current state

SAADA is at repository-foundation stage. The repository contains a dependency-free Python core for status, policy decisions, task lifecycle, dependency-aware planning, a local coordinator entry point, and in-memory approval/audit record primitives. It does not yet contain an application runtime, API, database, authenticated identity provider, or cloud deployment.

The architecture below is a target design to validate incrementally, not a claim that these systems already exist.

## Proposed logical layers

1. **Experience layer** — web/mobile interfaces and accessibility.
2. **API layer** — authenticated request handling, input validation, rate limits, and versioned contracts.
3. **Orchestration layer** — objective intake, deterministic task planning, dependency management, and human approval checkpoints.
4. **Domain modules** — isolated business capabilities with explicit interfaces.
5. **Data layer** — persistence, migrations, backups, retention, and access controls.
6. **Integration layer** — external providers behind adapters; no provider credentials in source code.
7. **Operations layer** — observability, audit events, CI, deployment controls, and incident procedures.

## Cross-cutting requirements

- Authentication and authorization are separate concerns.
- Enforce least privilege at every boundary.
- Validate and normalize untrusted input.
- Use structured logs without secrets or unnecessary personal data.
- Make retries idempotent where practical.
- Define timeouts, quotas, and failure behavior for external calls.
- Add tests for security-sensitive and business-critical behavior.
- Keep development, test, and production environments separate.
- Require authenticated, distinct human approval for sensitive operations; approval must be bound to the exact action and resource and protected against replay.

## Google Cloud integration gate

Cloud integration must not proceed until the owner confirms:
- the exact Google Cloud project and environment;
- required APIs and billing readiness;
- the workload identity and minimum roles;
- data location, retention, and backup requirements;
- monitoring, budget alerts, and rollback procedure.

Prefer Workload Identity Federation for CI where supported. Avoid downloaded service-account keys. Never grant broad Owner or Editor roles as a convenience.

## Decision process

Record material architecture choices in `docs/decisions/` using short Architecture Decision Records (ADRs). Each ADR should state context, options, decision, consequences, and date.
