# SAADA — Initial Security Model

**Status:** local prototype guidance; not a security certification or production control.

## Implemented safeguards

- Core status and planning functions do not perform network or cloud operations.
- `evaluate_action` uses an explicit allowlist; unknown and privileged actions are denied.
- Task planning checks dependencies, cycles, and invalid identifiers.
- Approval lifecycle records enforce a distinct requester and approver, bounded expiry, action/resource binding, and one-time consumption.
- `SecurityRepository` persists approvals transactionally in local SQLite.
- Audit events use a fixed, bounded schema and can be appended to local SQLite.
- SQLite repositories request FULL synchronous mode; recursive triggers reject ordinary UPDATE, DELETE, and replacement attempts against protected approval and audit rows.
- The local HTTP API validates its bearer token before opening the task database, limits request bodies, requires JSON content type, rejects duplicate JSON keys and non-standard constants, validates task IDs, and returns safe response headers.

## Critical limitations

- The HTTP API uses one shared bearer token. It does not establish human identity, roles, tenant boundaries, or per-user authorization.
- The approval persistence module is not exposed through the HTTP API. Its actor identifiers are data fields, not proof of identity. Do not use it to authorize real external actions.
- Approval records are not cryptographically signed. A privileged process or database administrator can modify the SQLite file or schema.
- Audit triggers provide append-only behavior through normal SQL operations, not tamper-proof or remote immutable logging.
- There is no managed secret store, external identity provider, rate limiting, remote audit destination, automated backup, recovery drill, production hosting, or independent security review.
- The development WSGI server is hard-restricted to `127.0.0.1`; non-loopback bind addresses are rejected. It must still not be treated as a production server.

## Required gates before external integrations

1. Select and configure an authoritative identity provider.
2. Derive actor identity from verified authentication context; never trust actor IDs from request bodies.
3. Implement server-side role and resource authorization with least privilege.
4. Persist approval decisions in trusted storage with concurrency control, replay prevention, expiry, and authenticated approver identity.
5. Require an execution gateway to re-check actor, action, resource, expiry, and one-time consumption immediately before execution.
6. Forward audit events to an access-controlled, remotely protected append-only destination and define retention.
7. Configure managed secrets, encrypted storage, backups, restore tests, monitoring, and incident response.
8. Test authorization failures, approval tampering/replay, audit delivery failures, rate limits, and privilege escalation.
9. Complete independent threat modeling and security review before staging or production release.

Never treat a green unit-test workflow as evidence that these production controls exist.
