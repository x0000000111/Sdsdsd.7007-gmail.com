# SAADA task transition and role policy

Status: implemented as pure application policy; not connected to API or database.

## State graph

| Current state | Allowed next states |
|---|---|
| queued | running, cancelled |
| running | blocked, succeeded, failed, cancelled |
| blocked | queued, running, cancelled |
| succeeded | none |
| failed | none |
| cancelled | none |

Terminal states are immutable. Repeating the current state is not a transition.
Unknown or malformed states are rejected.

## Role/action matrix

- reader: read-only task and status operations.
- operator: reader operations plus task creation and task transitions.
- security_reviewer: read-only operations plus security review.
- tenant_admin: read operations plus task creation and task transitions.

No role is granted deployment, IAM, billing, deletion, external-write, or membership-management actions by this matrix.

## Security boundary

The transition graph is a pure validation helper. It does not authenticate a caller,
resolve tenant membership, authorize task ownership, or write audit records. A future
repository transition must perform those checks under the verified tenant transaction,
lock the task row to prevent concurrent lost updates, validate the state graph, update
the task, and insert its audit event atomically. It must also implement operation-scoped
idempotency before the API contract is considered complete.

## Verification status

Unit tests were added for the graph and role matrix. They have not been executed in
this change, and no PostgreSQL integration, API integration, CI run, deployment,
or production data operation is claimed.
