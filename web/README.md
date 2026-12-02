# SAADA Web Interface

Arabic RTL dashboard for the SAADA local foundation. The development server serves the dashboard and API on one loopback origin.

## Run the integrated local dashboard

From the repository root, in a terminal:

```bash
export SAADA_API_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
export SAADA_DATABASE_PATH="$PWD/saada.sqlite3"
PYTHONPATH=src python3 -m saada.server
```

Open **http://127.0.0.1:8080** on the same device. Keep the terminal running while using the dashboard. Stop the development server with Ctrl+C.

The server rejects any bind address other than `127.0.0.1`. It is a development-only service and must not be exposed directly to a LAN, the public internet, or used as a production deployment.

## Integrated features

- Responsive Arabic RTL dashboard and local static assets.
- `GET /health` probe initiated by the user.
- Authenticated task list via `GET /v1/tasks`, task creation via `POST /v1/tasks`, and allowed state transitions via `POST /v1/tasks/{id}/transitions`.
- The user enters the local API token into the task page; it is held only in page memory, never browser storage, and can be cleared. Refreshing the page also clears it.
- Console remains a UI-only allowlist: `help`, `status`, `modules`, `clear`. It is not a shell.
- Static asset paths are served from a fixed allowlist with same-origin CSP and security headers.

## Security boundaries

- Task creation and state transitions are explicit user actions sent to the existing authenticated local API. The server remains authoritative for validation, authorization, and legal state transitions. The UI does not expose arbitrary SQL, shell commands, task deletion, or unrestricted API paths.
- The token is sent only to the same-origin local API in an Authorization header. Do not use this shared local-token mode on a multi-user or publicly reachable system.
- No credentials are stored in source files, browser storage, logs, or URL parameters.
- The UI has no remote fonts, analytics, third-party scripts, cloud dependencies, or external writes.
- Current API local-token mode is for loopback development. Tenant isolation, authenticated approval flows, hardened production gateway controls, and a production identity lifecycle remain separate readiness gates.

## Status semantics

A successful page load means only that static UI assets were served. The health endpoint confirms the local API process responds; it does not establish database integrity, running agents, monitoring, backup freshness, disaster recovery, or 24/7 availability. The task list is actual API data only after an authenticated successful response.
