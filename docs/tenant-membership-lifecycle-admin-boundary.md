# SAADA tenant membership lifecycle and administration boundary

Status: DESIGN ONLY — no SQL, runtime code, database role, grant, migration, or cloud resource changed.
Branch: saada/implementation-hardening-2026-12-03

## 1. Decision

Membership administration is a separate control-plane capability, not an extension of ordinary task permissions. The current API roles (reader, operator, security_reviewer, tenant_admin) do not receive membership-management, tenant-creation, IAM, billing, deployment, or external-write authority.

Do not add membership CRUD routes or wire the current API to the membership table until the bootstrap decision and target database privilege model are approved.

## 2. Current schema facts and consequences

- tenant_memberships has primary key (tenant_id, subject_id), so a subject has at most one membership row per tenant.
- Membership role is constrained to reader, operator, security_reviewer, or tenant_admin.
- active defaults to true; the schema does not currently define invitation, pending, suspended, expired, or deleted states.
- The task owner foreign key references (tenant_id, subject_id) with ON DELETE RESTRICT. Membership rows with owned tasks therefore cannot be physically deleted without an explicit retention/migration policy.
- FORCE ROW LEVEL SECURITY and the current policy expose only the row matching both transaction-local tenant and subject. An ordinary tenant_admin request cannot enumerate other members through this policy.
- No membership history, inviter, approver, reason, version, or change audit table is defined in the baseline migration.

These are schema observations, not a recommendation to weaken constraints or RLS.

## 3. Proposed lifecycle model

Use a future control-plane state machine; do not retrofit it into the current boolean column without a reviewed migration.

1. **Tenant provisioning:** create a tenant only through a separately authenticated, explicitly approved administrative workflow. Never create a tenant implicitly from a task request.
2. **Invitation:** an authorized control-plane actor records an invitation for a verified identity subject and a specific tenant. Invitations must be bound to the intended subject; email text alone is not proof of identity.
3. **Acceptance:** the invited person authenticates, and the control plane verifies that the authenticated immutable subject matches the invitation. Only then may an active membership be created.
4. **Role assignment:** assign the least-privilege role from the allowlist. Client-supplied role values are never authoritative.
5. **Suspension:** set membership inactive through the control plane, record actor, reason, timestamp, and version, and define the maximum authorization-cache/token freshness window.
6. **Reactivation:** require a new authorized decision and audit record. Do not silently reactivate on login.
7. **Role change:** require explicit authorization, record before/after roles, and invalidate or expire cached authorization decisions within the approved freshness bound.
8. **Removal:** prefer inactive/tombstoned membership while tasks or audit records reference the subject. Physical deletion requires a separate retention and referential-integrity decision.
9. **Tenant closure:** a distinct high-risk workflow with data retention, export, backup, and deletion approvals. It is not implied by tenant_admin.

## 4. Trust and authorization rules

- Identity provider verifies the bearer token; membership service trusts only its verified immutable subject.
- Tenant selector is untrusted input until the membership service proves an active exact (tenant, subject) relationship.
- Role comes from the authoritative membership record, never from request JSON, a custom JWT role claim, or a client header.
- A user cannot invite, activate, promote, suspend, or remove themselves through task API permissions.
- tenant_admin is a tenant task-administration role only under the current policy; it is not a membership administrator.
- security_reviewer remains read-only for task operations and cannot manage memberships.
- Membership resolver returns only the minimum fields required for authorization and cannot enumerate tenant members.
- No repository task call occurs until membership resolution and action authorization both succeed.
- On membership backend outage, fail closed with a service-unavailable outcome; do not treat an outage as an empty membership result.

## 5. Administrative separation of duties

Any future membership control plane must define separate capabilities for:

- tenant provisioning and closure;
- invitation creation and cancellation;
- invitation acceptance verification;
- membership activation and suspension;
- role assignment and role change;
- membership audit review;
- emergency access and break-glass procedures.

Prefer separate approver and executor identities for tenant creation, tenant closure, and privilege elevation. If a small deployment cannot support dual control, require explicit owner approval, strong re-authentication, immutable audit evidence, and a documented recovery path. Do not silently grant these capabilities to tenant_admin.

## 6. Required audit evidence

Every lifecycle event must record, at minimum:

- immutable event ID and request/correlation ID;
- tenant ID and target subject ID;
- actor identity and actor authority source;
- action and before/after state or role;
- timestamp from a trusted clock;
- reason or ticket/reference where applicable;
- result and failure category;
- approval identity where dual control applies.

Audit records must be append-only to ordinary application roles. Do not store bearer tokens, invitation secrets, passwords, or unnecessary personal data in audit metadata. Invitation tokens, if introduced, must be random, single-use, short-lived, stored as hashes, and excluded from logs.

## 7. Revocation and race semantics

Before implementation, choose and test one authorization freshness model:

- **Per-request authoritative lookup:** strongest freshness, but increases dependency load and availability coupling.
- **Short-lived signed membership decision:** requires a bounded TTL, signing-key management, revocation strategy, and a clear maximum stale-access window.
- **Transactional membership check:** can serialize selected operations with membership changes, but requires careful lock ordering and a proven database bootstrap path.

Define what happens when suspension races with an in-flight task mutation. A documented maximum stale-access window is mandatory. Do not claim immediate revocation unless the selected design proves it.

## 8. Required tests before implementation

1. Invitation can be accepted only by the exact authenticated subject it names.
2. Expired, cancelled, replayed, and malformed invitations are rejected.
3. No public or task API endpoint can create a tenant or membership.
4. Client-supplied tenant, subject, role, active flag, or actor is ignored/rejected.
5. A tenant_admin cannot promote themselves or another user through task routes.
6. A security_reviewer and reader cannot mutate tasks or memberships.
7. Inactive membership cannot read or mutate tenant resources.
8. Multiple active memberships require authenticated tenant selection; absent that mechanism, deny ambiguity.
9. Suspension and role changes meet the documented freshness bound under concurrent requests.
10. Runtime role cannot directly enumerate or mutate membership rows outside the approved resolver/control plane.
11. Membership changes create immutable audit evidence and roll back atomically if the audit write fails.
12. Physical deletion is blocked or handled according to the approved task/audit retention policy.
13. Resolver outage fails closed and makes zero task repository calls.
14. Restored backups preserve membership status, role, audit history, and referential integrity.

## 9. Blocking decisions

- Exact PostgreSQL provider/version, driver, pooler, and role attributes.
- Approved bootstrap lookup design and tenant-selection protocol.
- Identity-provider invitation binding and verified-subject semantics.
- Administrative actor model and who may provision the first tenant administrator.
- Membership history/audit storage and retention policy.
- Revocation freshness bound and in-flight mutation semantics.
- Tenant closure, data export, and deletion policy.
- Zero-cost isolated test environment and teardown proof.

## 10. Explicitly not done

No membership endpoint, invitation flow, table, column, function, trigger, role, grant, policy, migration, or administrative UI was created. No database was contacted and no tests were executed. No cloud resource, IAM, billing, or external integration was changed.

**Release decision: NO-GO for membership administration and cloud-native API integration until the bootstrap, control-plane, privilege, revocation, and test gates are approved and verified.**