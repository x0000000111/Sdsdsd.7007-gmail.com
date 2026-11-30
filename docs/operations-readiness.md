# SAADA operations readiness checklist

This checklist is an evidence record, not a claim that controls are already active.

| Area | Required evidence | Current status |
|---|---|---|
| Repository protection | Required review and CI rules on main and release branches | Not configured; development branch reports unprotected |
| Identity | Verified IdP integration, MFA policy, recovery and key rotation | Not implemented |
| Authorization | Server-side RBAC and tenant/resource isolation tests | Not implemented |
| Approvals | Authenticated approver, immutable binding, expiry, replay protection, atomic consumption | Local SQLite primitive only; not exposed as an authenticated API |
| Execution | Isolated execution gateway and immediate policy re-check | Not implemented |
| Secrets | Managed secret store, rotation, access audit | Not configured |
| Data | Managed storage, encryption, retention and access policy | Local SQLite prototype |
| Audit | Remote protected append-only sink and alerting | Local SQLite only |
| Backup and recovery | Automated backup, restore drill, documented RPO/RTO | Not configured or verified |
| Runtime | Production server, TLS ingress, network policy, resource limits | Local loopback development server only |
| Workers | Bounded retries, idempotency, dead-letter handling, cancellation | Not implemented |
| Observability | Metrics, traces, dashboards, alerts, incident runbooks | Not implemented |
| Cloud | Confirmed project, billing, region, APIs, runtime identity, least-privilege IAM | No deployment or cloud changes verified |
| Product | Approved initial workflows, acceptance criteria and evaluation set | Scope not yet formally approved |
| Release | Threat model, independent review, staging evidence, rollback and human authorization | Not approved |

## Evidence handling

For each item, record:
- owner and reviewer;
- implementation commit or cloud change reference;
- test or operational evidence;
- date verified;
- known limitations;
- rollback procedure.

Do not mark an item complete based on a plan, code comment, screenshot of a proposed configuration, or passing unit tests alone.

## Stop conditions

Stop deployment or external action if identity, authorization, approval, secrets, audit, backup, or rollback controls are missing or cannot be verified. Never compensate by granting broad Owner/Editor permissions or committing long-lived credentials.
