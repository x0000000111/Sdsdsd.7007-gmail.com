# SAADA aggregate analytics capability

Status: **IMPLEMENTED AS A PURE AGGREGATION MODULE; NOT YET CONNECTED TO AN API OR DATABASE**

## Capability

`src/saada/analytics.py` calculates privacy-preserving task aggregates from an iterable of already-authorized, tenant-scoped task records:

- total task count;
- counts by lifecycle state and priority;
- active and terminal task counts;
- successful task count;
- success percentage, explicitly calculated as succeeded / terminal tasks.

All state and priority buckets are returned in a stable order, including zero-count buckets. Missing priority defaults to `normal`; malformed states, priorities, or records are rejected.

## Privacy and security boundary

- The module performs no database access, network calls, telemetry export, or identity resolution.
- It does not accept a tenant identifier and cannot establish tenant authorization.
- The caller MUST resolve verified identity and active membership, then query only the authorized tenant scope before passing rows to this function.
- Only `state` and `priority` are read. Task IDs, titles, descriptions, subject IDs, and other fields are never included in the result.
- Do not expose this aggregate through an endpoint until tenant-scoped repository access, authorization, request IDs, rate limits, and audit policy are implemented and tested.
- Aggregates can still leak information for very small groups. Any future cross-tenant or public reporting needs minimum cohort thresholds and an explicit privacy review.

## Tests and limitations

Unit tests cover empty inputs, aggregate arithmetic, default priority, invalid values, malformed rows, and exclusion of identifying/free-text fields. These tests are committed but have not been executed in a CI or local environment in this change.

This is not a dashboard, live monitoring system, warehouse, or production analytics pipeline. PostgreSQL query integration, tenant authorization, time-window metrics, retention, dashboard UI, and monitoring remain separate work.

## Release boundary

No migration, cloud resource, billing, IAM, production database, deployment, or external write is part of this capability. Production release remains **NO-GO** until the API contract, membership bootstrap, PostgreSQL integration, operational controls, and recovery evidence are complete.
