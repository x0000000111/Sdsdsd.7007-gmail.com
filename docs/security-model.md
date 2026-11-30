# SAADA — Initial Security Model

**Status:** prototype guidance; not a security certification or production control.

## Current safeguards

- The core status contract performs no network, filesystem, or cloud operations.
- `evaluate_action` uses a strict allowlist for explicitly named local actions: status, audit construction, task lifecycle, and planning.
- Unknown actions and privileged operations (including cloud IAM changes, deployments, data deletion, and agent execution) are denied by default.
- Task planning is deterministic and checks dependencies, cycles, and invalid identifiers.
- Approval records bind one decision to one action and resource, require a distinct approver, expire within a bounded window, and can be consumed once.
- Audit events accept a small fixed set of fields and reject empty or oversized values.

## Important limitations

- The policy module does not authenticate a caller, establish identity, validate a real-world human approval, or execute an action.
- Approval requests are in-memory immutable records only. They are not persisted, cryptographically signed, or protected against a malicious caller fabricating records.
- The approval module is a lifecycle primitive, not an identity provider, authorization server, approval UI, or execution gateway.
- Audit events can now be appended to local SQLite and read with a bounded result limit. This is not tamper-evident storage: a database administrator or compromised process can still alter the file, and there is no remote replication, retention automation, or key-backed integrity proof.
- These primitives are not a substitute for server-side authorization, cloud IAM, secrets management, tamper-evident logging, threat modeling, or independent security review.
- `SecurityRepository` is a local persistence component only; it is not yet exposed through the HTTP API. No production environment or cloud integration is configured.

## Required gates before real integrations

1. Define user roles and integrate an authoritative identity provider.
2. Enforce authorization at the server and resource boundary, not only in application helpers.
3. Move approval records to trusted managed storage with authenticated approver identity, immutable decision history, concurrency protection, expiry, and replay prevention.
4. Require the execution gateway to re-check action, resource, actor, expiry, and one-time consumption immediately before execution.
5. Move audit events to an access-controlled, remotely protected append-only destination and define retention.
6. Add integration tests for authorization failures, approval tampering/replay, audit delivery failures, and privilege escalation attempts.
7. Test in an isolated staging project with least-privilege identities and budget alerts.

Never treat a green unit-test workflow as evidence that these production controls exist.
