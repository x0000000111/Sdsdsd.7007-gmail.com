# SAADA SSI — Server-Sent Events Contract (Design Only)

Status: proposed interface contract; not implemented or deployed.

## Purpose

Provide a future authenticated, server-to-client stream for operational status and alert notifications. This contract does not authorize client commands, external integrations, cloud changes, or background automation.

## Proposed endpoint

- GET /v1/events
- Transport: Server-Sent Events over HTTPS only.
- Authentication: the same trusted bearer-token verifier and issuer/audience checks used by the existing internal API.
- Authorization: only explicitly approved read roles; derive tenant/owner scope exclusively from verified identity claims.
- No query-string bearer tokens. Tokens must never appear in URLs or logs.

## Event envelope

Each event must include:
- id: opaque monotonically increasing identifier within the authorized stream scope; never expose another tenant's sequence or identifiers.
- event: allowlisted type, initially status, alert, or heartbeat.
- data: bounded JSON object validated against a versioned event schema.
- occurred_at: UTC RFC 3339 timestamp.

Do not stream raw logs, credentials, tokens, personal data, full task payloads, or unreviewed learning records. Alert payloads should contain only the minimum fields needed for display and triage.

## Delivery and resource controls

- Enforce a bounded per-client queue and maximum event size.
- Apply backpressure; disconnect slow consumers rather than allowing unbounded memory growth.
- Send periodic heartbeat comments; heartbeat frames are not business events.
- Support Last-Event-ID only after validating it against the authenticated stream scope. Replays must be bounded and owner-scoped.
- Apply connection, idle, and maximum stream-duration limits.
- Limit concurrent streams per subject and globally.
- Do not create a background polling loop per browser connection.

## Failure behavior

- Missing or invalid identity: reject before opening the stream.
- Insufficient role: deny access.
- Audit append failure: fail closed before stream establishment.
- Queue overflow or replay gap: emit a documented resynchronization-required event or close the stream; never silently claim complete delivery.
- Authorization revocation or tenant change: terminate the stream promptly.

## Browser and network protections

- Require TLS at the approved internal reverse proxy; no public listener by default.
- Set Cache-Control: no-store, X-Content-Type-Options: nosniff, and a restrictive CORS policy (same-origin unless a specific origin is approved).
- Avoid wildcard credentialed CORS.
- Validate Origin where browser cookie authentication is ever introduced; bearer-token mode remains the current design.
- No third-party analytics, telemetry, or automatic data export.

## Audit and observability

Record stream establishment, authorization outcome, termination reason, and replay/resynchronization outcome. Do not record bearer tokens or event bodies. Use UTC timestamps and stable request/stream correlation identifiers.

## Acceptance tests required before implementation

1. Unauthenticated and invalid-token requests cannot establish a stream.
2. Reader/operator scopes cannot receive another subject's events.
3. Invalid or foreign Last-Event-ID values cannot widen replay scope.
4. Queue size and event size are bounded under slow-consumer load.
5. Disconnect/reconnect does not duplicate or skip events silently.
6. Audit unavailability prevents stream establishment.
7. Revoked identity and role changes terminate active streams.
8. No event contains secrets, personal data, or raw internal logs.
9. CORS, cache, MIME, and TLS-proxy assumptions are verified.
10. Load tests prove bounded memory and connection behavior.

## Explicit non-goals

This document does not add SSE routes, event storage, a broker, WebSockets, ASGI, a frontend, a reverse proxy, TLS certificates, public ports, cloud resources, scheduled jobs, or third-party services. Those require a separate implementation review and tests. Any production network exposure or external data transfer requires explicit approval.
