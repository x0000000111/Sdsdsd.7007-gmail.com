# SAADA Web Interface

A dependency-free, Arabic RTL dashboard prototype for the SAADA local foundation.

## Preview locally

From the repository root:

```bash
python3 -m http.server 8080 --directory web
```

Open `http://127.0.0.1:8080`.

This serves static files only. It does not start the SAADA engine or expose the API. The Console supports only the built-in UI commands `help`, `status`, `modules`, and `clear`; it is not a shell.

## Current scope

- Responsive Arabic RTL navigation and dashboard.
- Clearly marked design-only agent roles and disconnected data panels.
- UI-only command console with a strict allowlist.
- Optional same-origin `GET /health` probe initiated by the user.
- No remote font, analytics, third-party scripts, credential storage, shell execution, or external writes.

## Integration contract

The page does not assume that API routes exist beyond the explicitly probed `GET /health`. It does not call task, approval, audit, or agent endpoints. Any future integration must use documented API contracts, authenticated identity, tenant/resource authorization, bounded requests, and explicit approval for sensitive operations. Never put API tokens in browser storage or source files.

## Status semantics

A successful static page load means only that the UI assets were served. It does not establish engine connectivity, running agents, database readiness, monitoring, or 24/7 availability. A health probe is informational and only reports the response returned by the same-origin endpoint.
