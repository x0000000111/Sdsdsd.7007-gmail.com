# SAADA — Initial Security Model

**Status:** prototype guidance; not a security certification or production control.

## Current safeguards

- The core status contract performs no network, filesystem, or cloud operations.
- `evaluate_action` uses a strict allowlist for two local, non-privileged action names: `status.read` and `audit.append`.
- Unknown actions and privileged operations (including cloud IAM changes, deployments, data deletion, and agent execution) are denied by default.
- Audit events accept a small fixed set of fields and reject empty or oversized values.

## Important limitations

- The policy module does not authenticate a caller, establish identity, validate an approval, or execute an action.
- The audit module creates an in-memory data structure only; it does not persist, transmit, protect, or rotate audit records.
- These primitives are not a substitute for server-side authorization, cloud IAM, secrets management, tamper-evident logging, threat modeling, or independent security review.
- No production environment or cloud integration is configured.

## Required gates before real integrations

1. Define user roles and an authoritative identity provider.
2. Enforce authorization at the server and resource boundary, not only in application helpers.
3. Design explicit approval workflows for privileged actions, including approver identity, scope, expiry, and replay protection.
4. Store audit events in an access-controlled, append-only destination and define retention.
5. Add integration tests for authorization failures, audit delivery failures, and privilege escalation attempts.
6. Test in an isolated staging project with least-privilege identities and budget alerts.

Never treat a green unit-test workflow as evidence that these production controls exist.
