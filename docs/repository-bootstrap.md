# SAADA repository bootstrap

This repository is public. Commit only source code, documentation, and templates containing placeholders. Never commit access tokens, private keys, service-account files, database dumps, user data, or production environment files.

## Current bootstrap state

- Repository default branch: `main`.
- Bootstrap changes are isolated on `feat/saada-bootstrap-config-20261206`.
- Existing application core and CI workflow are preserved.
- Connector activation, deployment, cloud resources, IAM, billing, and external writes remain disabled.
- No secrets or device data are required by these templates.

## Local configuration

1. Review `.env.example` and copy it to an untracked `.env`.
2. Replace the local database placeholder with a unique password. Do not reuse account passwords.
3. Review `config/saada.example.yaml` before adapting it to an environment.
4. The optional PostgreSQL service binds to loopback only. Start it explicitly with `docker compose up -d db`.
5. Keep sync and external connectors disabled until authentication, encryption, authorization, conflict handling, backups, and recovery tests are complete.

## Identity and audit

The existing identity integration documentation remains authoritative. Production identity requires a confirmed project, verified token audience and issuer, MFA policy, least-privilege runtime identity, and secret management. Do not add service-account JSON keys to this repository.

The existing audit implementation is tamper-evident but local SQLite storage alone is not immutable. Production requires independent protected retention and checkpoint verification.

## Validation before any release

- Run the repository CI and dependency audit.
- Test backup and restore using a separate database.
- Test concurrent updates, duplicate event delivery, stale versions, offline recovery, and sensitive-change review.
- Verify that no environment file, secret, database, or user data is tracked.
- Review the pull request before merging. No deployment is implied by merging configuration templates.
