# SAADA

A secure, modular foundation for an assistant and workflow-orchestration platform.

> **Current status:** local prototype under development. No cloud resources are provisioned, no deployment is active, and this repository has not changed external account permissions.

## Principles

- Least privilege and secret isolation.
- Verify before changing external systems.
- Separate planning, approval, and execution.
- Human authorization for privileged operations.
- Auditable changes and explicit operational ownership.

## Implemented capabilities

- Dependency-free Python core and validated task lifecycle.
- Dependency-aware task planning and a local coordinator (planning only).
- Fail-closed local action policy.
- SQLite task repository with transactional state transitions.
- Local WSGI API for health and authenticated task CRUD/transitions.
- Optional Google Identity Platform/Firebase Admin ID-token verification mode with revocation checks and explicit custom-claim RBAC (integration code only; no cloud tenant configured).
- Bounded JSON parsing, duplicate-key rejection, non-standard constant rejection, safe response headers, and method validation.
- SQLite approval lifecycle persistence with expiry, distinct requester/approver, action/resource binding, one-time consumption, and FULL synchronous durability mode.
- SQLite audit event persistence with FULL synchronous durability and append-only update/delete/replacement guards.

## Important limitations

This is not a production service. The default local-token mode uses one shared bearer token and is for loopback development only. An optional Google Identity Platform mode now verifies provider-issued ID tokens and enforces a small explicit role allowlist, but no Identity Platform tenant, sign-in provider, custom claims, or cloud runtime has been configured. Neither mode provides tenant isolation or independent human approval. Approval and audit persistence are local SQLite prototypes; append-only triggers are not tamper-proof against a database administrator or compromised process. There is no remote audit sink, cloud deployment, external action executor, automated backup, or disaster-recovery process.

The OpenAPI document includes future planning and approval routes for design purposes; those routes are not currently exposed by the HTTP server.

## Intelligence engine

A provider-neutral, analysis-only multi-engine orchestration kernel is available in `src/saada/engine.py`. It supports capability-based routing, bounded specialist fan-out, response validation, failure isolation, and disagreement-to-human-review behavior. It does not yet connect to a live model provider or execute tools. See `docs/intelligence-engine.md`.

## Run checks

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Run the local API prototype

Set a private random token of at least 32 characters and a database path:

```bash
export SAADA_API_TOKEN='replace-with-a-private-random-token-of-at-least-32-characters'
export SAADA_DATABASE_PATH='./saada.sqlite3'
PYTHONPATH=src python3 -m saada.server
```

The development server is hard-restricted to `127.0.0.1` (non-loopback `SAADA_HOST` values are rejected) and exposes `GET /health`, authenticated `GET/POST /v1/tasks`, `GET /v1/tasks/{task_id}`, and `POST /v1/tasks/{task_id}/transitions`. Send the token using `Authorization: Bearer $SAADA_API_TOKEN`. The Python standard-library WSGI server is for local development only; do not expose it directly to the internet or treat the shared token as production authentication.

## Cloud integration

The user has selected Google Cloud project `teak-brook-516307-i6`; project access, IAM, billing, APIs and configuration have not been verified. Cloud integration remains intentionally unconfigured. The next safe step is read-only access verification, followed by a narrowly scoped GitHub Actions Workload Identity Federation design. Review billing status, required APIs, region, runtime identity, least-privilege IAM roles, budget alerts and rollback plan before making changes. Prefer workload identity federation or short-lived credentials over service-account keys. Never commit credentials, tokens, private keys or personal data.

See `docs/identity-platform-setup.md` for the staged plan and explicit blockers.

## License

No license has been selected. Do not assume the code is available for unrestricted reuse.
