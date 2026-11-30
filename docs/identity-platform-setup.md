# Google Identity Platform integration

## Selected integration

SAADA's first production identity adapter targets Google Identity Platform using the Firebase Admin Python SDK. The SDK verifies signed ID tokens, expiry and project audience; SAADA enables revocation/disabled-user checking. This is a backend verification integration, not a configured identity tenant or client application.

Official references:
- https://cloud.google.com/identity-platform/docs
- https://firebase.google.com/docs/auth/admin/verify-id-tokens
- https://firebase.google.com/docs/reference/admin/python/firebase_admin.auth

## Implemented repository behavior

- `src/saada/firebase_identity.py` provides an optional Firebase Admin verifier.
- It uses Application Default Credentials (ADC); no service-account JSON key is required or accepted by SAADA configuration.
- It verifies ID tokens with `check_revoked=True` and checks project issuer, audience, and subject.
- `SAADA_AUTH_MODE=identity_platform` opts the API into this verifier. In this mode the shared local bearer token is not accepted and no fallback exists.
- Verified custom claim `saada_role` is the only role source. Email, request bodies, query parameters and arbitrary headers never grant roles.
- Supported roles are deliberately narrow: `reader`, `operator`, and `security_reviewer`. Unknown roles and actions are denied.
- The dependency is optional and isolated in `requirements-identity.txt`; the base local prototype remains dependency-free.

## Configuration for a future controlled deployment

1. Confirm the exact Google Cloud project ID and ownership with the project owner.
2. Enable Identity Platform only after reviewing billing, data location, allowed sign-in providers, abuse protections, MFA policy, authorized domains, and budget alerts.
3. Install optional dependency: `python -m pip install -r requirements-identity.txt`.
4. Run the service under a dedicated runtime identity with least-privilege permissions and ADC. Do not download or commit service-account keys.
5. Set `SAADA_AUTH_MODE=identity_platform` and `GOOGLE_CLOUD_PROJECT=<confirmed-project-id>`.
6. Configure sign-in client(s) to send Identity Platform ID tokens over HTTPS.
7. Assign `saada_role` custom claims only from a separately controlled administrative process after verifying the person's authorization. Never let users set their own role.
8. Test revocation, disabled users, key rotation, provider outage, wrong project, wrong audience, unknown role, and tenant boundaries before production.

## Current blockers and non-actions

No project has been selected or modified by this change. Identity Platform has not been enabled, no user pool or sign-in provider has been created, no user has been granted a role, and no Google Cloud IAM or billing setting has been changed. No credentials were created or stored.

The existing local token mode remains the default for local development only. It is not production identity. Production deployment must also complete branch protection, secret management, tenant isolation, durable remote audit, backup/restore, monitoring, independent review, and a controlled release process.
