# SAADA Agent Architecture

**Status:** initial declarative design; no autonomous agent runtime is implemented.

## Roles

| Agent | Intended responsibility | Current local scope |
|---|---|---|
| Discovery | Organize repository and service-status information | `status.read`, `task.read` |
| Security | Review local security posture and append bounded audit events | `status.read`, `task.read`, `audit.append` |
| Engineering | Inspect tasks and prepare deterministic plans | `status.read`, `task.read`, `task.plan` |
| Operations | Inspect local operational status and task state | `status.read`, `task.read` |
| Governance | Inspect governance state and record audit events | `status.read`, `task.read`, `audit.append` |

The role registry in `src/saada/agents.py` is declarative. Its authorization helper only returns an allow/deny decision; it never executes an action.

## Mandatory boundaries

- Agent scopes are intersected with the global fail-closed policy; an agent cannot expand global permissions.
- No agent can approve its own work or grant approvals.
- No agent can change IAM, billing, secrets, cloud resources, production deployments, or external data.
- Unknown agents and actions are denied.
- A green test run does not establish authenticated identity or production authorization.
- Human approval remains required for privileged changes, and must be enforced by a trusted server-side identity and execution gateway before any future external executor is added.

## Future runtime prerequisites

Before enabling model-backed or background agents, implement and independently review:

1. Verified workload and human identities; no shared-token identity assumptions.
2. Server-side role/resource authorization and isolated per-agent credentials.
3. Signed, expiring, one-time approvals bound to actor, action, and resource.
4. A narrow execution gateway that re-checks policy immediately before execution.
5. Remote protected audit, secret management, rate limits, monitoring, and incident response.
6. Isolated staging, adversarial authorization tests, rollback, and explicit release approval.

## Rollout sequence

1. Declarative role registry and unit tests (current change).
2. Read-only repository and environment inventory adapters.
3. Sandboxed analysis and test execution.
4. Human-reviewed proposals for external changes.
5. Only after all gates: separately authorized staging integrations.

This document does not claim that any agent is running, that Google Cloud is connected, or that external permissions have changed.
