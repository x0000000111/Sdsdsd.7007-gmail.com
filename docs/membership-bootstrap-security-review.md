# SAADA membership bootstrap security review

Status: PROPOSED — design review only; no database roles or policies changed.

## Problem

The baseline migration applies FORCE ROW LEVEL SECURITY to
`tenant_memberships`. Its policy requires both
`app.tenant_id` and `app.subject_id` to be set. The application cannot
safely discover an active membership through an ordinary query before it
knows which tenant context to set. Setting a tenant or subject from request
JSON would turn the bootstrap into a caller-controlled authorization boundary.

## Required trust sequence

1. Verify the bearer token cryptographically (issuer, audience, signature,
   expiry and relevant revocation policy).
2. Take the subject identifier only from the verified token's immutable
   subject claim. Never accept it from request JSON or headers.
3. Resolve a tenant selection against a trusted tenant selector or an
   explicitly scoped tenant identifier. A tenant identifier is a selector,
   not proof of membership.
4. Ask a narrowly scoped database bootstrap capability whether the exact
   (tenant, verified subject) pair has an active membership; return only the
   minimum identity context needed by the application.
5. Only after success, begin the business transaction and set
   `app.tenant_id` and `app.subject_id` transaction-locally.
6. Perform all tenant-owned reads and writes under FORCE RLS and explicit
   tenant predicates. Reject missing, inactive, ambiguous, or malformed
   membership.

## Options requiring environment verification

### A. Narrow database function

A SECURITY DEFINER function can expose only an active-membership lookup, but
it is safe only if its owner and execution environment are proven safe:
- fixed, trusted search_path and fully qualified object names;
- no dynamic SQL and no caller-controlled SQL identifiers;
- strict input validation and exact tenant + subject matching;
- return only the minimum fields (for example role and active status);
- PUBLIC execute revoked; EXECUTE granted only to the runtime identity;
- function owner is a dedicated non-login role with only the capabilities
  required for this lookup, and its RLS behavior is explicitly tested.

The current repository does not establish whether the target PostgreSQL
service permits the required ownership/RLS arrangement. FORCE RLS also means
a table owner is subject to policies unless it has BYPASSRLS. Do not assume
that SECURITY DEFINER alone bypasses RLS, and do not grant BYPASSRLS or broad
table ownership as a shortcut.

### B. Trusted control-plane lookup

A separately authenticated control-plane service can resolve membership
before opening the tenant-scoped transaction. This avoids an RLS bootstrap
function but introduces a service boundary, availability dependency, and
credential-management requirements. It is not implemented.

## Mandatory acceptance tests before implementation is approved

- no tenant context: bootstrap returns no membership for unknown subject;
- valid active membership: returns only the intended tenant and role;
- inactive membership: denied;
- subject from a different tenant: denied;
- caller cannot enumerate memberships or infer other users' membership;
- runtime identity cannot directly bypass RLS or read membership tables
  outside the intended bootstrap capability;
- function EXECUTE grants are least-privilege and PUBLIC is denied;
- function owner, FORCE RLS behavior, and Cloud SQL compatibility are
  verified against the actual target database;
- transaction-local context is cleared at transaction end on pooled
  connections;
- concurrent membership revocation is handled according to a documented
  authorization freshness policy.

## Current decision

NO-GO for implementing or deploying the bootstrap capability until the
actual PostgreSQL provider/version, runtime database role, migration role,
and supported RLS/role capabilities are confirmed. No role, grant, policy,
or production database was changed by this review.
