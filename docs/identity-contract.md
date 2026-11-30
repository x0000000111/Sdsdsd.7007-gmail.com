# SAADA identity and authorization contract

**Status:** implementation contract; no identity provider is configured and no authentication integration is implemented by this document.

## Purpose and trust boundary

SAADA must distinguish a verified human identity from a caller-supplied identifier. The current shared bearer token is suitable only for the documented local prototype and must not be treated as production identity.

The identity adapter is the only component allowed to turn an external authentication result into a trusted principal. API handlers, agents, task payloads, and approval records must not establish identity from request-body fields, query parameters, arbitrary headers, email addresses, or user-editable metadata.

## Required authentication contract

A future provider adapter must:

1. Accept only the explicitly configured issuer and expected audience/client.
2. Verify token signatures using the issuer's published keys and an approved algorithm allowlist; reject unsigned tokens and algorithm/key confusion.
3. Validate issuer, audience, expiry, not-before, issued-at policy, and required subject claim.
4. Handle signing-key rotation safely and fail closed when verification cannot be completed.
5. Use stable opaque subject identifiers as principal IDs. Email and display name are optional profile attributes, never authorization keys.
6. Enforce the configured authentication assurance and MFA policy for sensitive operations.
7. Avoid logging bearer tokens, cookies, authorization headers, raw identity tokens, or unnecessary profile data.
8. Support revocation/session invalidation policy appropriate to the chosen provider and token lifetime.

## Trusted principal

After successful verification, the adapter may produce a minimal immutable principal:

| Field | Meaning | Rule |
|---|---|---|
| `issuer` | Verified token issuer | Must equal configured issuer |
| `subject` | Stable provider subject | Required; opaque identifier |
| `audience` | Verified intended audience | Must include configured audience |
| `issued_at` | Token issue time | Validated against clock-skew policy |
| `expires_at` | Token expiry | Must be in the future |
| `auth_time` | Authentication time, if supported | Required for configured step-up policies |
| `assurance` | Verified authentication strength, if supported | Must satisfy action policy |
| `scopes` | Provider-granted scopes | Not a substitute for SAADA authorization |

The principal is created only by trusted server-side verification code. Callers cannot construct or override it.

## Authorization contract

Authentication answers “who presented this request?” Authorization answers “may this principal perform this action on this resource now?”

- Deny by default. Unknown actions, roles, resources, and policy versions are denied.
- Authorize each request on the server, including reads and background jobs.
- Scope decisions to the principal, action, resource, tenant, and current policy version.
- Do not infer roles from email domain, display name, client-side claims, or possession of a shared token.
- Separate human roles from agent/service identities. An agent receives only narrowly scoped delegated authority and cannot grant itself new permissions.
- Re-check authorization immediately before any external side effect.
- Keep authentication scopes distinct from application roles and resource permissions.
- Record the decision outcome and reason code without recording credentials or unnecessary personal data.

## Approval and execution boundary

For consequential actions, approval is a separate control from authentication and authorization:

1. The authenticated requester creates an immutable proposal containing action, target resource, normalized parameters or parameter digest, policy version, and expiry.
2. The server resolves requester identity from the verified principal; request-body actor IDs are ignored.
3. A distinct authenticated approver must have the required approval permission and assurance level.
4. Approval is bound to the exact proposal and expires. Changes to action, target, parameters, or policy version invalidate it.
5. The execution gateway atomically consumes the approval and re-checks requester authorization, approver eligibility, expiry, replay/idempotency, and current policy immediately before execution.
6. If identity, policy, approval, or audit verification is unavailable, execution fails closed.
7. Planning and dry-run operations remain separate from execution. No agent can bypass this boundary.

## Error and failure behavior

- Missing, malformed, expired, revoked, wrong-issuer, wrong-audience, or unverifiable credentials: reject without revealing sensitive validation detail.
- Identity provider or key-discovery outage: reject protected operations; never fall back to the shared development token.
- Unknown principal, role, tenant, action, or resource: deny.
- Policy or approval store unavailable: deny consequential operations.
- Audit sink unavailable: apply the explicitly approved fail-closed policy for consequential actions; do not silently discard required audit events.

## Required test matrix

Before enabling an identity adapter, tests must cover:

- valid token from the configured issuer and audience;
- wrong issuer, wrong audience, expired token, future not-before, malformed token, missing subject;
- invalid signature, unsigned token, disallowed algorithm, unknown key, key rotation, and key-service outage;
- clock skew boundaries and authentication freshness/step-up requirements;
- forged actor IDs in body, query, and headers;
- cross-tenant access, role escalation, revoked principal, unknown role/action, and resource-level denial;
- agent attempting permission expansion or acting outside delegated scope;
- approval self-approval, wrong approver role, changed target/parameters, expiry, replay, concurrent consumption, and policy-version change;
- identity, authorization, approval, and audit dependencies failing closed.

## Configuration decisions required before implementation

The project owner must explicitly select and approve:

- identity provider and tenant/organization boundary;
- allowed issuer, audience/client ID, signing algorithms, and key-rotation behavior;
- MFA/authentication assurance policy and sensitive-action step-up rules;
- role and permission model, resource/tenant model, and administrator recovery process;
- token/session lifetime, revocation behavior, and incident response owner;
- data residency, privacy/retention requirements, and approved audit destination.

Do not place client secrets, signing keys, refresh tokens, or production credentials in Git, issues, pull requests, or test fixtures. Use a managed secret store and short-lived credentials when the provider and deployment are selected.

## Acceptance gate

This contract is satisfied only when a provider adapter, server-side authorization enforcement, negative security tests, approval/execution integration, operational key-rotation/revocation procedures, and independent review are implemented and evidenced. A design document or passing local unit tests alone does not satisfy the gate.
