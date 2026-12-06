# SAADA SSI Frontend–Backend Integration Contract

## Status and boundary
This is an integration contract, not a claim that a frontend has been merged or that a live transport is running. The previous application repository/path and frontend stack have not yet been identified. The existing SAADA repository describes an authenticated WSGI task API and a read-only-by-default connector boundary; this contract defines the safe interface for a future UI adapter.

## Transport
- Use same-origin HTTPS for browser-to-backend requests. For local-only operation, bind the backend to loopback (127.0.0.1) and terminate TLS at a locally controlled reverse proxy with a locally trusted certificate. Do not expose the service on 0.0.0.0 or a public interface by default.
- Use Server-Sent Events (SSE) over the same authenticated HTTPS origin for one-way live status and alert updates. Do not introduce a third-party realtime broker or cloud messaging service in the zero-cost/offline profile.
- Do not enable permissive CORS. Prefer same-origin deployment; if a separate origin is later approved, allow only the exact UI origin and required methods/headers.
- Require the existing trusted identity-verifier boundary. Never trust decoded but unverified JWT claims. Enforce role checks on the server for every endpoint.
- Do not put bearer tokens in URLs, browser localStorage, logs, event payloads, or audit records. Use secure, HttpOnly, SameSite cookies with CSRF protection where cookie sessions are selected; otherwise use a memory-only token lifecycle managed by the approved identity adapter.
- Apply CSP, HSTS for HTTPS deployments, frame-ancestors restrictions, input validation, request-size limits, rate limits, and security headers at the application/reverse-proxy boundary.

## Proposed read-only UI endpoints
The endpoint names below are a proposed contract and are not yet implemented:
- `GET /api/v1/health` — minimal readiness status; no secrets or infrastructure inventory.
- `GET /api/v1/validation/runs` — paginated run summaries visible to the authenticated subject.
- `GET /api/v1/validation/runs/{run_id}` — per-engine status, schema status, decision, timestamps, and non-sensitive finding codes.
- `GET /api/v1/alerts` — paginated alerts scoped to the authenticated subject.
- `GET /api/v1/alerts/stream` — authenticated SSE stream with event IDs, heartbeat, and reconnect support.

No endpoint in this contract accepts deployment, IAM, billing, deletion, external synchronization, or arbitrary command requests. Any later write endpoint requires a separately reviewed schema, authorization policy, approval workflow, audit event, and explicit user authorization.

## Event envelope
Every UI event is a minimized projection, not the raw learning/audit event. It may include:
- `event_id`, `occurred_at_utc`, `run_id`, `severity`, `status`, `component`, `finding_code`.
It must exclude credentials, tokens, personal data, raw datasets, private keys, environment variables, and unredacted stack traces. Event IDs are opaque and timestamps are UTC.

## Frontend adapter
The UI should consume a typed API client generated from or checked against a versioned OpenAPI contract. The adapter maps backend states to UI states; it must not independently decide that a run is accepted. The backend remains authoritative and fail-closed. The UI should show stale/disconnected state clearly and must not present cached data as live.

## Isolation and data flow
- Default to local-only processing and local storage.
- No telemetry, analytics beacons, external fonts, CDNs, remote scripts, or third-party notification services in the isolated profile.
- SSE reconnects only to the same origin. No cross-origin event fan-out.
- Use bounded queues and retention; dropped events must be observable through sequence gaps and a resync request.
- Encryption at rest and backups are handled by the host/storage layer and must be verified independently; this contract alone does not prove encryption or complete isolation.

## Integration acceptance gates
1. Identify and inspect the actual prior frontend repository and its license, build system, routes, dependencies, and secret handling.
2. Agree the UI framework and language versions; do not silently rewrite the existing application.
3. Implement the API adapter and OpenAPI schema in the backend, preserving the current identity and audit boundaries.
4. Test unauthenticated access, wrong roles, subject isolation, CSRF/CORS, token leakage, malformed events, replay, SSE reconnect, stale data, and rate limiting.
5. Verify no outbound network requests from the isolated UI profile.
6. Run frontend and backend tests together in CI; publish no deployment and create no cloud resources during this phase.

## Current implementation status
- The repository has an existing authenticated WSGI task API described in its README.
- The JSON Schema contract validator and dual-engine event gate are now part of the CI workflow.
- The proposed validation-run and alert endpoints, SSE transport, OpenAPI document, frontend adapter, and frontend merge are not implemented yet.
- No TLS proxy, local certificate, live event stream, or end-to-end frontend/backend test has been configured.
