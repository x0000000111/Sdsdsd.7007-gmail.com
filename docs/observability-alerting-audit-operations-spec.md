# SAADA observability, alerting, and audit operations specification

Status: DESIGN ONLY — no monitoring service, telemetry exporter, alert, log sink, cloud resource, or runtime instrumentation changed.
Branch: saada/implementation-hardening-2026-12-03

## 1. Objectives and non-goals

Observability must make service health, security events, audit delivery, and recovery status measurable without exposing tenant content or creating unbounded cost. It is not permission to enable paid telemetry, export private data, or deploy agents.

## 2. Signal model

### Metrics
- Request count and latency by route template, method, and status class; never by tenant ID, subject, task ID, or raw path.
- Authentication failures by sanitized reason category.
- Authorization denials by role/action category without identity labels.
- Database pool utilization, connection wait, transaction duration, and bounded error classes.
- Repository create/transition outcomes and idempotency replay/conflict counts.
- Audit outbox pending count, oldest-event age, delivery attempts, and terminal failures.
- Readiness dependency status and restore-drill result timestamp.
- Process CPU/memory only where the runtime provides these metrics without paid add-ons.

Metric labels must have bounded cardinality. Do not label by user, tenant, task, request ID, email, token, or arbitrary exception text.

### Logs
- Structured fields: UTC timestamp, severity, service/version, environment, request ID, route template, action, status, duration, sanitized error category.
- Security events: authentication rejection, authorization denial, membership state change, role change, privilege boundary violation, and suspicious cross-scope access attempts.
- Operational events: startup/shutdown, readiness transition, database connectivity, outbox delivery result, backup/restore operation, and configuration version.
- Never log bearer tokens, cookies, passwords, API keys, private keys, connection strings, invitation secrets, raw request bodies, full task descriptions, or unnecessary personal data.
- Do not put tenant or subject identifiers in broadly accessible logs. If correlation is operationally necessary, use a keyed pseudonymous identifier with restricted access and documented rotation/retention.

### Traces
- Trace service boundaries and database operations with sampling and bounded attributes.
- Exclude SQL bind values, authorization headers, request bodies, and tenant/user identifiers.
- Ensure trace exporters are disabled until destination, residency, retention, access, and zero-cost requirements are approved.

## 3. Alert catalogue

| Alert | Trigger concept | Required response |
|---|---|---|
| API unavailable | Liveness failures across the approved window | Verify process and rollback status |
| Readiness degraded | Required dependency unhealthy | Check database/membership dependency; do not bypass auth |
| Authentication anomaly | Sudden sustained increase in invalid tokens | Check issuer/key rotation/provider status |
| Authorization anomaly | Sustained denial spike or privilege boundary violation | Review sanitized security events |
| Cross-tenant isolation failure | Any confirmed unauthorized cross-scope result | Critical incident; stop traffic and preserve evidence |
| Database saturation | Pool exhaustion or sustained connection wait | Check bounded pool and query health; no automatic scaling without cost approval |
| Audit backlog | Oldest pending event exceeds approved SLO | Inspect publisher, sink, retries, and poison events |
| Audit delivery failure | Repeated terminal delivery failures | Preserve events; alert reviewer; never discard silently |
| Backup failure | Scheduled backup evidence missing or failed | Treat recovery readiness as degraded |
| Restore drill overdue/failure | No passing restore evidence in approved interval | Keep release gate closed |
| Unexpected spend/resource | Any resource or billing signal inconsistent with zero-cost policy | Stop provisioning/automation and require owner review |

Thresholds and notification destinations must be explicitly set from service SLOs and verified zero-cost channels. Do not invent numerical thresholds or configure paid paging services.

## 4. Audit event integrity and access

- The transactional outbox is the source for business/security audit events; ordinary API runtime must not read or mutate audit history.
- A separate publisher identity may read/claim only the events required for delivery and must not mutate tasks, memberships, or authorization data.
- Delivery is at-least-once. Consumers deduplicate by immutable event ID; do not claim exactly-once delivery.
- Preserve original event identity and integrity metadata across retry, archive, and restore.
- Define retention, deletion, legal hold, and access review before selecting a destination.
- Restrict audit search/export to approved reviewers; record reviewer access itself.
- Never include secrets or full user-generated content in event metadata.

## 5. SLO and operational readiness

Before setting targets, measure a representative zero-cost test environment and define:
- availability measurement window and exclusions;
- request latency percentiles and route classes;
- acceptable error budget;
- database dependency timeout and pool bounds;
- maximum audit delivery lag;
- backup frequency and retention;
- measured recovery point objective (RPO) and recovery time objective (RTO);
- incident owner, escalation, and rollback decision authority.

Do not claim SLO compliance, RPO, or RTO until measured and reviewed.

## 6. Privacy, security, and cost gates

Before any telemetry is enabled, approve:
1. Exact data fields and cardinality.
2. Destination, region/residency, encryption, access roles, and retention.
3. Exporter/agent resource footprint and network egress.
4. Billing implications for ingestion, storage, queries, dashboards, alerts, and retention.
5. Redaction tests proving tokens and content cannot leak.
6. A disable/rollback procedure and evidence that disabling telemetry does not impair core authorization/audit correctness.

Under SAADA's zero-fee rule, default telemetry is local and disabled until a genuinely zero-cost destination and resource budget are verified. No auto-provisioning or paid alert channel.

## 7. Required validation tests

1. Metrics contain no high-cardinality identifiers.
2. Logs redact tokens, secrets, cookies, request bodies, and task content.
3. Trace spans contain no credentials, SQL bind values, or tenant/user identifiers.
4. Authentication and authorization events are distinguishable without leaking identity.
5. Outbox backlog and delivery failure are observable without API access to audit tables.
6. Publisher cannot mutate task or membership records.
7. Duplicate event delivery is safely deduplicated by event ID.
8. Poison events remain retained and visible for review.
9. Alert thresholds avoid noisy single-event paging except critical isolation/security failures.
10. Telemetry destination outage cannot fail open authorization or silently discard audit events.
11. Retention and deletion controls are testable.
12. Restore drill verifies audit continuity and monitoring configuration.
13. Telemetry can be disabled without affecting task transactions or authorization.
14. Cost review confirms no fees, egress charges, or idle resources.

## 8. Current state and next gate

No monitoring backend, alert channel, telemetry exporter, or audit publisher has been deployed or tested in this work. Existing audit outbox is a repository primitive, not a running delivery pipeline. The next implementation gate is to verify the zero-cost local observability option and test log/metric redaction before considering any external sink.

**Release decision: NO-GO until operational signals, audit delivery, alert ownership, privacy controls, and restore evidence are implemented and verified.**