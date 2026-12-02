# SAADA audit outbox consumer threat model

Status: DESIGN REVIEW ONLY. No worker, SQL, grant, secret, or cloud resource was created.
Branch: `saada/implementation-hardening-2026-12-03`

## Purpose and trust boundary

The task API writes audit events into `audit_outbox` in the same transaction as task mutations. A separate consumer is expected to deliver those events to an audit sink. The consumer is a privileged boundary: it can read events across subjects and potentially across tenants, so it must not share the ordinary API runtime identity.

## Assets

- Integrity and completeness of mutation audit events.
- Confidentiality of actor identifiers and event metadata.
- Tenant separation.
- Delivery state (`delivered_at`, `delivery_attempts`).
- Evidence needed for incident response and compliance.

## Threats and required controls

### T1 — API runtime reads another subject's audit events

The current RLS policy is tenant-scoped, not actor-scoped. A task API runtime with SELECT permission could read all outbox rows for its active tenant.

**Control:** grant no outbox SELECT to the ordinary task API identity. Keep API INSERT narrowly scoped. Verify privileges with `has_table_privilege` and role membership tests under the actual provider.

### T2 — Publisher can mutate task or membership data

A broadly privileged worker could become a lateral path to application data.

**Control:** isolate publisher identity and grant only the minimum outbox operations required. Prefer a narrowly scoped claim/deliver interface over broad table access where provider support allows. Never grant task or membership DML to the publisher.

### T3 — Duplicate or concurrent delivery

Workers may crash after external delivery but before recording `delivered_at`, causing retries. Multiple workers may select the same pending row.

**Control:** define at-least-once delivery explicitly; use stable `event_id` as sink idempotency key; claim rows atomically with row locking / SKIP LOCKED where supported; persist attempt counts and bounded retry/backoff. Do not claim exactly-once delivery unless the sink and transaction boundary prove it.

### T4 — Event loss or silent poison messages

Malformed payloads or repeated sink failures can block progress or be silently skipped.

**Control:** validate event schema before delivery; define dead-letter/quarantine behavior with alerting; never mark delivered before sink acknowledgement; record failure reason without storing credentials or sensitive payload copies.

### T5 — Cross-tenant or forged actor attribution

A compromised caller or weak insert grants might forge `tenant_id` or `actor_subject`.

**Control:** API must derive tenant and actor only from verified identity plus trusted active membership, not request JSON. Keep tenant context transaction-local. Add database constraints or a carefully designed trusted write path to enforce actor/tenant membership where feasible without breaking bootstrap. Test hostile tenant/actor substitution.

### T6 — Audit tampering or premature deletion

The current schema permits delivered markers and attempt counts but does not itself establish immutability, retention, archival, or deletion policy.

**Control:** define append-only event semantics, restricted update columns, retention period, archival destination, legal hold, and deletion authority. Separate event creation permissions from delivery-status updates. Preserve event_id and integrity evidence in the archive.

### T7 — Metadata leaks secrets or personal data

The JSONB metadata field accepts arbitrary JSON. Current repository code writes limited task metadata, but the schema does not enforce a safe allowlist.

**Control:** define event-specific schemas and allowlisted metadata keys; prohibit tokens, credentials, full request bodies, and unnecessary personal data. Apply size limits and structured redaction before insertion.

## Minimum role separation to validate

| Identity | Intended access | Must not have |
|---|---|---|
| Migration owner | DDL during controlled migration | Runtime credentials |
| Task API runtime | Required task DML; outbox INSERT; own idempotency rows | Outbox SELECT across tenant, DDL, membership administration, BYPASSRLS |
| Membership/control plane | Narrow membership lookup/provisioning path | General task mutation unless separately justified |
| Outbox publisher | Claim/read pending events and update delivery state through a constrained path | Task or membership DML; tenant provisioning; DDL |
| Audit reader | Read approved archived/delivered audit data under a separate authorization model | Mutation and publisher credentials |

This is a target matrix, not a statement that these roles or grants currently exist.

## Required integration tests

1. API role cannot SELECT outbox rows, including same-tenant rows for other actors.
2. API role cannot UPDATE or DELETE existing audit events.
3. Publisher cannot read or mutate tasks or memberships.
4. Publisher can claim only pending rows and cannot forge event contents.
5. Two concurrent publishers do not claim the same row simultaneously.
6. Sink timeout followed by retry uses the same event_id.
7. Sink acknowledgement followed by worker crash is safely deduplicated.
8. Failed events remain observable and are not marked delivered.
9. Tenant/actor mismatch is rejected at the trusted write boundary.
10. Retention and archive restore preserve event IDs and integrity evidence.

## Release gate

Do not implement the worker or issue grants until the PostgreSQL provider/version, pooling mode, role capabilities, and zero-cost isolated test environment are confirmed. Do not add a broad SECURITY DEFINER function as a shortcut. No production data or third-party audit sink should be contacted during tests.

**Decision: NO-GO for publisher implementation and production release; proceed only with provider-neutral design and isolated tests after the environment is known.**
