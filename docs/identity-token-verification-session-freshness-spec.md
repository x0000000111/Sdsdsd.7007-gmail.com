# SAADA identity token verification and session freshness specification

Status: SECURITY SPECIFICATION ONLY — no verifier implementation, identity-provider setting, secret, runtime route, or cloud resource changed.
Branch: saada/implementation-hardening-2026-12-03

## 1. Current source-level finding

The current WSGI API accepts an injected identity_verifier and then checks issuer, audience, and subject shape. The verifier implementation is not established by the API file itself. The existing tests use a fake verifier that returns fixed claims; they do not prove cryptographic signature validation, expiry enforcement, key rotation, revocation behavior, or production Identity Platform configuration.

The API currently authorizes from a saada_role token claim. That is incompatible with the target server-side membership model. Do not connect this legacy API to the PostgreSQL repository.

## 2. Required token verification contract

A production verifier must establish all of the following before returning claims:

1. Accept only the configured token type and expected signing algorithm; reject algorithm substitution and unsigned tokens.
2. Validate the cryptographic signature using trusted issuer keys obtained through the provider's documented discovery/JWKS mechanism.
3. Validate issuer exactly against the configured identity project/tenant.
4. Validate audience exactly against the configured project/client audience.
5. Validate expiration (exp) and issued-at (iat); reject tokens outside the approved clock-skew tolerance.
6. Validate subject (sub) as a non-empty bounded immutable identity key.
7. Validate any required authentication-time (auth_time) or recent-authentication condition for sensitive control-plane operations.
8. Handle signing-key rotation safely: refresh trusted keys on an unknown key ID, use bounded cache lifetime, and fail closed if keys cannot be refreshed when required.
9. Enforce an explicit revocation/freshness policy. If immediate revocation is not checked on every request, document and test the maximum stale-token window.
10. Return normalized verified claims only. Never treat custom role, tenant, membership, or authorization claims as authoritative.

## 3. Token lifecycle and freshness

Define separate policies for ordinary task requests and high-risk control-plane actions:

- Ordinary requests: bounded token lifetime and a documented revocation/freshness strategy.
- Membership changes, privilege elevation, tenant closure, and other sensitive actions: require recent authentication and authoritative membership checks; these actions remain outside the ordinary task API.
- Signing key rollover: support old/new trusted keys during the provider-defined overlap without accepting arbitrary keys.
- Clock skew: set a small explicit tolerance and test boundary timestamps.
- Revocation: specify how disabled users, revoked refresh tokens, and compromised sessions are detected, and what maximum delay is acceptable.
- Identity-provider outage: do not accept unverified cached tokens indefinitely; use only a documented bounded stale-key policy and fail closed when trust cannot be established.

Do not claim that checking JWT exp alone provides immediate account/session revocation.

## 4. Authorization handoff

After successful token verification:

1. Extract only verified sub.
2. Resolve exact active membership from the trusted membership bootstrap/control plane.
3. Derive role from the authoritative membership record.
4. Authorize the requested action using the server-side role/action matrix.
5. Establish transaction-local tenant and subject context only after membership proof.
6. Invoke the repository with explicit tenant and subject scope.

Ignore or reject request-supplied subject, tenant, role, owner, active status, or membership claims. A saada_role claim in an otherwise valid token must never grant permissions.

## 5. Required negative tests

1. Invalid signature is rejected.
2. Unsigned token and disallowed algorithm are rejected.
3. Wrong issuer is rejected.
4. Wrong audience is rejected.
5. Expired token is rejected.
6. Future issued-at beyond tolerance is rejected.
7. Missing, blank, or oversized subject is rejected.
8. Unknown key ID triggers a bounded trusted-key refresh; refresh failure fails closed.
9. Key rotation accepts only keys published by the configured trusted issuer.
10. Revoked/disabled session is rejected according to the documented freshness bound.
11. Identity-provider or key-fetch outage does not cause indefinite trust of stale keys.
12. Custom saada_role, tenant_id, and membership claims cannot elevate access.
13. Membership lookup outage causes no repository call.
14. Inactive or ambiguous membership causes no repository call.
15. Sensitive control-plane action requires the approved recent-authentication condition.
16. No logs or error responses contain raw tokens, signing keys, or sensitive claim payloads.

## 6. Evidence required before approval

- Exact identity provider and project/tenant configuration.
- Verifier library and pinned version, including documented algorithm and issuer validation behavior.
- Evidence that signature, issuer, audience, exp, iat, and subject are validated.
- Trusted key discovery URL and cache/rotation behavior.
- Revocation strategy and measured/defined maximum stale-session window.
- Clock synchronization and allowed skew.
- Sanitized tests for all negative cases above.
- Confirmation that no custom role claim is used for authorization.

## 7. Explicitly not done

No identity provider was contacted or configured. No signing keys, tokens, credentials, or secrets were accessed. No verifier code was changed. No tests were executed. No database, IAM, billing, or cloud resource was changed.

**Release decision: NO-GO for production identity integration until verifier guarantees, revocation freshness, authoritative membership, and negative tests are evidenced.**