# SAADA idempotency lifecycle and concurrency specification

Status: SPECIFICATION / STATIC REVIEW ONLY. No runtime code, migration, database, or CI job was changed or executed.
Branch: `saada/implementation-hardening-2026-12-03`

## Current implementation observed

The repository reserves keys with a unique primary key over `(tenant_id, subject_id, idempotency_key)`. The reservation, task mutation, audit-outbox insert, and response-body update are intended to share one transaction. The request fingerprint is SHA-256 over canonical JSON. Reuse with a different fingerprint raises `IdempotencyConflict`.

Create-task fingerprints include normalized title, description, and priority. Transition fingerprints include operation, task UUID, target state, and reason. Request IDs are not included in either fingerprint. The table stores `response_status`, but replay queries currently fetch only `request_hash` and `response_body`.

## Lifecycle decision required

The current code writes `expires_at = now() + interval '24 hours'`, but replay does not compare it with the current time and no cleanup process exists. The docstring explicitly says expired rows remain reserved until a separate cleanup deletes them.

These facts mean the current field is not an active 24-hour key expiry. It is a retention timestamp with no implemented enforcement.

**Recommended safe default:** keep keys non-reusable. Treat `expires_at` as the earliest eligible cleanup time, not permission to reuse a key. Retain records long enough to cover client retry windows, operational incident investigation, and audit requirements. A cleanup job, if ever added, must delete only records whose retention deadline has passed and whose replay obligations have expired. Do not delete or replace a key in the request path.

If product requirements later demand reuse, define a generation/tombstone protocol and prove concurrent delete/reinsert behavior before implementation. A naive delete-on-expiry can allow a late retry to create a second task.

## Response contract

Before API integration, replace the implicit body-only replay result with one stable repository result shape, for example:

- `status_code`: original status (201 for create, 200 for transition);
- `body`: the original response JSON object;
- optionally a versioned response/content-type envelope if the API contract needs it.

Both first execution and replay must return the same status and semantically identical body. The API layer must not reconstruct a different response from current task state. Decide whether replay metadata headers are needed; do not store volatile transport headers.

The stored `response_status` must be read and validated on replay. Reject malformed/incomplete stored records fail-closed. A schema constraint for allowed status values and a consistency rule requiring status/body to be either both null or both populated should be considered in a provider-reviewed migration.

## Fingerprint rules

1. Fingerprint the validated, normalized semantic request, not raw JSON formatting.
2. Include operation identity and resource identity to prevent cross-operation replay.
3. Include every field that changes the mutation.
4. Exclude transport-only values such as request IDs, trace IDs, and retry counters.
5. Define Unicode normalization policy before hashing; do not silently normalize existing user content without a product decision.
6. Version the canonicalization format before future changes; otherwise a software upgrade can make an identical retry hash differently.
7. Never include secrets or raw bearer tokens in the fingerprint input or logs.

The current create and transition fingerprints are deterministic for their present fields, but they have no explicit fingerprint-version marker. This should be resolved before a long-lived production API is promised.

## Concurrency and failure semantics

The unique key plus `INSERT ... ON CONFLICT DO NOTHING` is intended to serialize concurrent requests for the same scope/key. Under PostgreSQL, the conflicting insert may wait for the competing transaction. The follow-up SELECT and transaction isolation level determine whether the committed row is visible. This must be tested against the exact driver, provider, and isolation configuration; fake cursors cannot establish it.

Required semantics:
- Same scope + same key + same fingerprint: one mutation; all callers receive the same stored result.
- Same scope + same key + different fingerprint: no second mutation; deterministic conflict.
- Different tenant or subject: independent key namespace.
- Different operation/resource with same key in same scope: conflict because operation/resource are fingerprinted.
- Failure before commit: reservation, mutation, audit row, and response record all roll back.
- Connection loss during commit: caller may not know whether commit succeeded; retry with the same key must resolve to the committed result or safely execute once.
- Concurrent conflicting task transitions: row lock serializes the task update; the second operation must re-read state and fail/replay according to its own key.

Do not claim exactly-once execution across the network. The achievable contract is one committed database mutation per idempotency scope/key, with safe client retries; external side effects require their own outbox and idempotent consumer.

## Required real-PostgreSQL test matrix

1. Two concurrent identical create requests with one key create exactly one task and one audit event.
2. Two concurrent identical transition requests produce one state mutation and one audit event.
3. Concurrent same-key/different-payload requests produce one winner and one conflict.
4. Different tenant and different subject scopes do not collide.
5. Replaying create returns the original 201 status and body.
6. Replaying transition returns the original 200 status and body.
7. A simulated failure after task insert but before audit insert rolls back all rows.
8. A simulated connection loss around commit is safely resolved by retry.
9. Expired-but-retained keys remain reserved under the recommended non-reuse policy.
10. Cleanup cannot race with an in-flight retry or permit duplicate creation.
11. Runtime role cannot read or modify another subject's idempotency records.
12. Pool reuse does not leak transaction-local tenant/subject settings between requests.
13. Fingerprint canonicalization remains stable across supported application versions.
14. Corrupt or incomplete stored response rows fail closed and are observable.

## Release gate

Do not add cleanup jobs, alter retention, change the schema, or integrate the API until the database provider/version, transaction isolation, connection pooler mode, and zero-cost isolated test environment are confirmed. Do not run paid CI or touch shared/production data.

**Decision: NO-GO for production idempotency claims until response status replay, lifecycle semantics, and real concurrency tests are implemented and verified.**
