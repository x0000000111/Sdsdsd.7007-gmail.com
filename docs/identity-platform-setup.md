# Google Identity Platform integration

## Selected integration

SAADA's first production identity adapter targets Google Identity Platform using the Firebase Admin Python SDK. The SDK verifies signed ID tokens, expiry and project audience; SAADA enables revocation/disabled-user checking. This is a backend verification integration, not a configured identity tenant or client application.

**Project selected by the user:** `teak-brook-516307-i6` (confirmation received in chat on 2026-11-30). This records the intended project only; it does not prove that SAADA or this session can access it, or that the project is correctly configured.

Official references:
- https://cloud.google.com/identity-platform/docs
- https://firebase.google.com/docs/auth/admin/verify-id-tokens
- https://firebase.google.com/docs/reference/admin/python/firebase_admin.auth
- https://cloud.google.com/iam/docs/workload-identity-federation

## Implemented repository behavior

- `src/saada/firebase_identity.py` provides an optional Firebase Admin verifier.
- It uses Application Default Credentials (ADC); no service-account JSON key is required or accepted by SAADA configuration.
- It verifies ID tokens with `check_revoked=True` and checks project issuer, audience, and subject.
- `SAADA_AUTH_MODE=identity_platform` opts the API into this verifier. In this mode the shared local bearer token is not accepted and no fallback exists.
- Verified custom claim `saada_role` is the only role source. Email, request bodies, query parameters and arbitrary headers never grant roles.
- Supported roles are deliberately narrow: `reader`, `operator`, and `security_reviewer`. Unknown roles and actions are denied.
- The dependency is optional and isolated in `requirements-identity.txt`; the base local prototype remains dependency-free.

## Staged setup plan

1. **Project selection — confirmed by user:** `teak-brook-516307-i6`.
2. **Access verification — pending:** an authorized project administrator must confirm the project is accessible and inspect current IAM, billing, APIs, region and organization policies. No access has been tested by this session.
3. **Read-only identity — pending:** establish a dedicated, least-privilege inspection path. Do not grant Owner or Editor.
4. **Federation — pending:** configure GitHub Actions Workload Identity Federation with an attribute condition restricted to the exact repository and intended branch/environment. Grant only the narrowly scoped service-account impersonation permission required by the workflow. Do not create or store long-lived service-account keys.
5. **Identity Platform — pending approval:** review billing, data location, allowed sign-in providers, abuse protections, MFA policy, authorized domains and budget alerts before enabling the service.
6. **Runtime — pending:** install the optional dependency, use ADC from a dedicated runtime identity, and set `SAADA_AUTH_MODE=identity_platform` and `GOOGLE_CLOUD_PROJECT=teak-brook-516307-i6` only in a controlled environment.
7. **Roles and tests — pending:** assign `saada_role` only through a separately controlled administrative process. Test revocation, disabled users, key rotation, provider outage, wrong project, wrong audience, unknown role and tenant boundaries.
8. **Release — blocked:** complete branch protection, tenant isolation, protected remote audit, secrets management, backup/restore, monitoring, independent security review and explicit release authorization.

## Configuration for a future controlled deployment

- Install optional dependency: `python -m pip install -r requirements-identity.txt`.
- Run the service under a dedicated runtime identity with least-privilege permissions and ADC. Do not download or commit service-account keys.
- Configure sign-in clients to send Identity Platform ID tokens over HTTPS.
- Never let users set their own role.

## Current blockers and non-actions

The project ID is selected but project access and configuration are **not verified**. Identity Platform has not been enabled, no user pool or sign-in provider has been created, no user has been granted a role, and no Google Cloud IAM, billing or deployment setting has been changed. No credentials were created or stored. No live token or cloud API test has been performed.

The existing local token mode remains the default for local development only. It is not production identity.