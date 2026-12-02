# SAADA API request pipeline and contract traceability

Status: DESIGN / TRACEABILITY ONLY — no API source, tests, database, or deployment settings changed.
Branch: saada/implementation-hardening-2026-12-03

## Decision

The current src/saada/api.py must remain a legacy compatibility surface. Do not attach it to PostgresTaskRepository or expose it as the new cloud-native API until trusted membership bootstrap and the environment entry gates are resolved.

This document defines the request pipeline the future API adapter must implement and the evidence required at each boundary.

## Required request pipeline

1. **Assign request correlation ID.** Generate a cryptographically random server-side ID, or accept a bounded caller ID only under an explicit policy. Never use it for authorization. Return it in every error response as required by the OpenAPI Error schema.
2. **Route and method validation.** Match exact route templates and allowed methods. Return consistent 404/405 behavior without disclosing tenant data.
3. **Bearer parsing.** Require one well-formed Bearer token. Do not log token contents.
4. **Cryptographic identity verification.** Verify signature, issuer, audience, expiry, and configured revocation/freshness policy. Treat verifier exceptions as authentication failure; do not expose details.
5. **Verified subject extraction.** Use only the verified immutable sub. Reject missing, blank, or oversized values. Ignore/reject request-supplied subject, tenant, owner, or role.
6. **Authoritative membership resolution.** Resolve membership from a trusted backend using verified subject only. Require exactly one active membership until an authenticated tenant-selection protocol exists. Fail closed on zero, malformed, inactive, ambiguous, or unavailable lookup.
7. **Action authorization.** Evaluate the role/action matrix using the resolved membership role, never a token saada_role claim. Security reviewer remains read-only. Tenant-admin membership does not grant IAM, billing, deployment, or external-write capabilities.
8. **Strict HTTP validation.** Enforce content type, bounded body size, JSON object shape, no unknown fields where the contract says so, field lengths/enums, UUID path syntax, bounded pagination, and required idempotency key. Never trust authorization facts in request JSON.
9. **Repository boundary.** Pass only resolved tenant ID and verified subject plus validated operation data. Repository starts transaction-local RLS context and includes explicit tenant/subject predicates. No SQLite fallback.
10. **Atomic mutation.** For create/transition, task mutation, audit-outbox event, and idempotency response must commit or roll back together.
11. **Response mapping.** Return documented response envelopes and original idempotent status/body on replay. Map hidden cross-tenant resources to the same not-found behavior as absent resources.
12. **Safe observability.** Emit structured logs with request ID, route, action, outcome, and sanitized error category. Never log tokens, secrets, full descriptions, arbitrary metadata, or raw request bodies.

## Contract traceability

| Contract item | Required implementation evidence | Current state |
|---|---|---|
| GET /health/live | Process-only health; no DB dependency | Not implemented in current WSGI API |
| GET /health/ready | Bounded dependency check; truthful 503 when unavailable | Not implemented |
| GET /v1/tasks | Membership, role check, bounded limit/cursor, items/next_cursor | Legacy route only; incompatible |
| POST /v1/tasks | Server UUID, strict CreateTask schema, required idempotency key, item envelope | Legacy route only; incompatible |
| POST /v1/tasks/{id}/transitions | Membership, transition permission, row lock, audit, idempotency | Repository primitive exists; route absent |
| Error response | error and request_id; stable status mapping | Legacy error bodies incompatible |
| Authentication | Signature/issuer/audience/expiry/freshness verification | Existing verifier injection checks some claims; freshness/revocation policy not established here |
| Authorization | Server-side membership role | Not integrated |
| Tenant isolation | Trusted bootstrap + transaction-local context + FORCE RLS | Repository context primitive exists; membership bootstrap unresolved |
| Audit | Atomic transactional outbox | Repository mutation primitives exist; API not integrated |
| Replay | Original status and body | Status is stored but current replay path reads only body; incomplete |

## HTTP status mapping to specify and test

- 400: malformed JSON, invalid fields, invalid cursor, missing/invalid idempotency header.
- 401: missing/invalid bearer token or invalid verified identity.
- 403: valid identity with no active/authorized membership or action denied; do not leak membership existence details beyond approved policy.
- 404: task absent or outside caller's authorized scope.
- 409: idempotency fingerprint conflict or invalid state transition.
- 500: unexpected internal failure with generic body and request ID.
- 503: trusted membership backend, required database dependency, or mandatory audit path unavailable.
- 405: known route with unsupported method, with an Allow header.
- 404: unknown route.

The final policy must distinguish an unavailable membership backend (503) from a successfully queried backend that returns no active membership (403/401 according to approved identity policy). Do not silently treat backend failure as no membership.

## Security invariants for contract tests

1. Token role claims cannot elevate or reduce authoritative membership role.
2. Request JSON and headers cannot choose another tenant or subject.
3. An inactive membership cannot access any task route.
4. Ambiguous memberships are denied until secure tenant selection exists.
5. Security reviewer cannot create or transition tasks.
6. Reader cannot mutate tasks.
7. Cross-tenant and cross-subject task IDs return indistinguishable not-found responses.
8. Membership backend failure produces 503 and no repository call.
9. Authorization denial produces no mutation and no idempotency reservation.
10. Database/audit failure rolls back mutation and returns no success response.
11. Every error response includes a request ID.
12. No route invokes legacy SQLite storage in the cloud-native application.
13. Readiness has bounded timeouts; liveness remains independent of PostgreSQL.
14. Returned task fields conform to the OpenAPI schema; no internal metadata is exposed.

## Open blocking decisions

- PostgreSQL provider/version, driver, pooler, and transaction isolation.
- Trusted membership bootstrap and tenant-selection behavior.
- Token revocation/freshness policy and verifier guarantees.
- Request-ID generation and logging/retention policy.
- Exact status mapping for absent vs inactive membership.
- Response envelope for repository idempotency replay, including stored HTTP status.
- Readiness dependency list and timeout budget.
- Zero-cost isolated test execution path.

## Explicitly not done

No API adapter was written, no current route was modified, no membership bootstrap or SECURITY DEFINER function was implemented, no migration was applied, and no test/CI/deployment was run. No cloud resource, IAM, billing, or external integration was changed.

**Release decision: NO-GO for cloud-native API integration and production exposure until all blocking decisions are resolved and contract plus PostgreSQL integration tests pass.**