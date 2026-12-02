# SAADA membership bootstrap decision record

Status: BLOCKED DESIGN DECISION — no SQL, runtime code, database object, role, grant, or cloud resource changed.
Branch: `saada/implementation-hardening-2026-12-03`

## Decision

Do not wire `ActiveMembershipResolver` to the current `tenant_memberships` table yet. The baseline migration forces row-level security on that table, and its policy requires both transaction-local tenant and subject settings. Before a tenant is known, an ordinary runtime query cannot safely discover the membership needed to establish those settings.

A bootstrap capability is therefore a separate, security-critical trust boundary. It must not be implemented by setting a caller-supplied tenant context and hoping RLS will validate it.

## Verified current behavior

- The API verifies an injected bearer identity and checks issuer, audience, and subject shape, but authorizes using the `saada_role` token claim.
- `ActiveMembershipResolver` validates records returned by an injected callable; it does not query PostgreSQL or authenticate a tenant selector.
- `tenant_memberships` has a composite key of tenant and subject, and the RLS policy scopes both tenant and subject.
- `tenant_transaction` sets `app.tenant_id` and `app.subject_id` transaction-locally only after a caller already has a trusted tenant/subject context.
- The repository methods explicitly include tenant and owner predicates, but depend on the caller to authenticate and resolve membership first.

## Required input before choosing an implementation

The following environment facts are currently unknown and must be confirmed from the actual target environment, not inferred:

1. PostgreSQL provider and service tier.
2. Exact PostgreSQL major/minor version and extensions supported.
3. Whether the provider has managed roles or restrictions on SECURITY DEFINER functions.
4. Runtime database role attributes, memberships, grants, and whether it is owner, superuser, or has BYPASSRLS.
5. Migration identity and how it is separated from the runtime identity.
6. Connection pooling/proxy behavior and transaction-pooling mode.
7. Whether one verified subject may belong to multiple tenants, and the intended authenticated tenant-selection UX.
8. Whether a genuinely zero-cost isolated test database is available.

## Candidate patterns — not approved yet

### Pattern A: narrow membership lookup function

Potentially acceptable only after provider-specific proof:
- Dedicated non-login function owner, not the application runtime identity.
- Fixed safe `search_path`; schema-qualified references; no dynamic SQL.
- Inputs limited to tenant selector and verified subject; strict validation.
- Returns only the minimum membership result, never a membership listing.
- Explicitly revoke PUBLIC execution and grant only to the runtime role.
- Prove the function owner cannot mutate membership or unrelated tables.
- Test RLS interaction, function ownership, grants, and malicious input on the exact provider/version.
- Do not assume SECURITY DEFINER automatically bypasses RLS safely or that its owner has the desired behavior.

### Pattern B: trusted control-plane membership lookup

A separately authenticated control-plane service may resolve membership without exposing a broad database bypass. This introduces another service, identity, network boundary, availability dependency, and potentially cost. It is not compatible with the zero-cost rule unless a verified no-cost deployment and operation path exists.

### Pattern C: preselected tenant plus RLS-scoped lookup

The client may submit a tenant selector, but that selector is never authorization. A narrow lookup must prove the exact (tenant, verified subject) active membership before the application starts its tenant transaction. This still requires a safe bootstrap capability and careful handling of multiple memberships.

## Security invariants

- JWT signature, issuer, audience, expiry, and revocation policy are verified before membership lookup.
- Subject comes only from the verified token.
- Tenant selector is untrusted input until membership proof succeeds.
- Role comes only from the authoritative active membership row.
- No active membership, inactive membership, malformed result, lookup outage, or ambiguous selection fails closed.
- No task repository call occurs before membership proof.
- After proof, each business operation uses one transaction and one connection for transaction-local RLS context and repository SQL.
- Runtime role cannot create/alter roles, alter policies, modify memberships, bypass RLS, or perform DDL.
- Membership changes are audited through a separately reviewed administrative path; ordinary task API roles cannot manage memberships.

## Required proof tests

1. A subject cannot use another tenant's selector to obtain membership.
2. A valid member can resolve only the exact active membership.
3. Inactive, deleted, malformed, and ambiguous memberships are denied.
4. Runtime identity cannot directly enumerate memberships outside its authorized scope.
5. Runtime identity cannot change membership roles or active status.
6. Function invocation is denied to PUBLIC and unrelated roles.
7. Function cannot be abused through search-path shadowing or SQL injection.
8. RLS remains enforced for task reads/writes after membership resolution.
9. Connection reuse does not retain tenant context across transactions.
10. All failure paths make zero task repository calls and reveal no cross-tenant existence information.

## Decision gate

No provider-specific SQL or application adapter should be written until the environment facts above are known and a candidate pattern has a reviewed privilege model. This is an intentional security hold, not an implementation omission.

## Explicitly not done

No cloud account or database was accessed in this review. No migration was applied. No database role, function, grant, policy, secret, CI workflow, or cloud resource was created or modified. No tests were executed.

**Release decision: NO-GO.**
