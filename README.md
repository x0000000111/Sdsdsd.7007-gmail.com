# SAADA

A secure, modular foundation for the SAADA project.

> Status: foundation and local planning prototype. No cloud resources are provisioned, no deployment is active, and no external account permissions are changed by this repository.

## Project principles

- **Security first:** least privilege, secret isolation, explicit human approvals for privileged actions.
- **Verify before change:** inspect, test, and review changes before applying them.
- **Modular architecture:** keep capabilities separated behind clear interfaces.
- **Auditable operations:** document decisions, changes, and operational outcomes.
- **Human control:** production deployments and cloud IAM changes require an authorized human review.

## Current capabilities

- Dependency-free Python core.
- Validated in-memory task lifecycle and stable priority ordering.
- Dependency-aware task planning with cycle detection.
- Local coordinator entry point that validates an objective and returns a plan.
- Fail-closed local action policy.
- In-memory approval lifecycle with distinct approver, bounded expiry, action/resource binding, and one-time consumption.
- Minimal audit-event data contract.

These are library primitives, not a deployed service. Approval and audit records are not durable, and the project does not yet authenticate users or execute external actions.

## Getting started

Run the core checks with:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Review `docs/architecture.md`, `docs/security-model.md`, and `docs/roadmap.md` before extending the system.\n\n## Run the local API prototype\n\nSet a private random token of at least 32 characters and a database path, then run the development server (binds to loopback by default):\n\n```bash\nexport SAADA_API_TOKEN='replace-with-a-private-random-token-of-at-least-32-characters'\nexport SAADA_DATABASE_PATH='./saada.sqlite3'\nPYTHONPATH=src python3 -m saada.server\n```\n\nThe server exposes `GET /health` and authenticated `GET/POST /v1/tasks`, `GET /v1/tasks/{task_id}`, and `POST /v1/tasks/{task_id}/transitions`. Use `Authorization: Bearer $SAADA_API_TOKEN`. The Python standard-library WSGI server is for local development only; do not expose it directly to the internet or treat the shared token as production authentication.

## Cloud integration

Google Cloud integration is intentionally not configured yet. Before enabling it, identify the exact project, required APIs, billing status, runtime identity, and minimum IAM roles. Prefer workload identity federation or another short-lived credential mechanism over long-lived service-account keys. Never commit credentials, tokens, private keys, or personal data.

## License

No license has been selected yet. Until one is added, do not assume this code is available for unrestricted reuse.
