# PostgreSQL task transition implementation

Status: IMPLEMENTED AS A REPOSITORY PRIMITIVE — NOT API-INTEGRATED OR PRODUCTION-VERIFIED

Branch: `saada/implementation-hardening-2026-12-03`

## Behavior

`PostgresTaskRepository.transition_task` performs the following in one database transaction:

1. Sets transaction-local tenant and subject context through `tenant_transaction`.
2. Reserves an idempotency key scoped by tenant and verified subject.
3. On an existing key, locks the record and either replays its stored response or rejects a mismatched request fingerprint.
4. Selects the requested task using tenant, owner, and task identifiers with `FOR UPDATE`.
5. Validates the current-to-next state using the pure transition graph.
6. Updates the task state and timestamp.
7. Inserts a durable `task.transition` audit-outbox event.
8. Stores the response for idempotent replay.

Any exception inside the transaction must roll back the reservation, task mutation, audit event, and response record together. The connection is closed in a finally block.

## Trust boundary

The method is not an authentication or authorization boundary. Its caller must already have:
- cryptographically verified the identity token;
- resolved exactly one active membership through a trusted membership backend;
- checked `transition_task` permission for the resolved role;
- supplied tenant and subject values derived only from that verified context.

The method scopes the mutation to the task owner. It does not implement administrator-wide task management.

## Idempotency scope

The fingerprint includes operation name, normalized task UUID, target state, and reason. The key is scoped by tenant and subject in the current schema. Reusing a key across create and transition operations with the same tenant/subject will correctly produce a fingerprint conflict rather than silently replay a different operation.

## Remaining verification

- Existing tests use fake DB-API objects; they do not prove PostgreSQL SQL semantics.
- Run integration tests against the exact supported PostgreSQL provider/version and actual non-owner runtime role.
- Verify row-lock behavior under concurrent transitions and duplicate idempotency requests.
- Verify FORCE RLS, explicit predicates, transaction rollback, connection-pool context isolation, and audit-outbox atomicity.
- Verify cursor timestamp adaptation using the actual driver.
- Do not expose this primitive through the current WSGI API: it still authorizes from the legacy `saada_role` claim and has no authoritative tenant-membership bootstrap.
- No migrations, database connections, cloud resources, CI workflows, deployment, IAM changes, or billing actions were performed.

## Release decision

NO-GO for API integration and production use until membership bootstrap, API contract integration, and real PostgreSQL integration/concurrency tests pass under the intended runtime role.
