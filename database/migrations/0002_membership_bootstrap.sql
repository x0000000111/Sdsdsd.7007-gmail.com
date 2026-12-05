-- SAADA membership bootstrap: narrowly scoped RLS-safe resolver.
-- Apply only with the reviewed migration identity. No application credentials
-- or cloud resources are created by this migration.

DO $roles$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'saada_membership_fn_owner') THEN
    EXECUTE 'CREATE ROLE saada_membership_fn_owner NOLOGIN NOBYPASSRLS';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'saada_membership_resolver') THEN
    EXECUTE 'CREATE ROLE saada_membership_resolver NOLOGIN NOBYPASSRLS';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'saada_app_runtime') THEN
    EXECUTE 'CREATE ROLE saada_app_runtime NOLOGIN NOBYPASSRLS';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname = 'saada_audit_publisher') THEN
    EXECUTE 'CREATE ROLE saada_audit_publisher NOLOGIN NOBYPASSRLS';
  END IF;
END
$roles$;

-- Enforce the intended attributes even if these roles pre-existed.
ALTER ROLE saada_membership_fn_owner NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE saada_membership_resolver NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE saada_app_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE saada_audit_publisher NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;

GRANT USAGE ON SCHEMA public TO saada_membership_fn_owner;
GRANT USAGE ON SCHEMA public TO saada_membership_resolver, saada_app_runtime;
GRANT SELECT ON TABLE public.tenants, public.tenant_memberships
  TO saada_membership_fn_owner;

-- A dedicated SELECT policy gives the NOLOGIN function owner only the row
-- visibility needed by the fixed, parameterized resolver function.
DROP POLICY IF EXISTS membership_bootstrap_lookup ON public.tenant_memberships;
CREATE POLICY membership_bootstrap_lookup ON public.tenant_memberships
  FOR SELECT TO saada_membership_fn_owner USING (true);

-- The membership bootstrap function accepts a tenant external key
-- and a verified token subject, returns only that subject's active membership,
-- and never returns membership rows for other subjects or tenants.
-- RLS policy helper: check active membership at statement time so a
-- membership revocation cannot leave a stale API authorization usable.
CREATE OR REPLACE FUNCTION public.is_active_tenant_member(
  p_tenant_id uuid,
  p_verified_subject text
)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog
AS $function$
  SELECT EXISTS (
    SELECT 1
    FROM public.tenant_memberships AS m
    WHERE m.tenant_id = p_tenant_id
      AND m.subject_id = p_verified_subject
      AND m.active IS TRUE
  )
$function$;

ALTER FUNCTION public.is_active_tenant_member(uuid, text)
  OWNER TO saada_membership_fn_owner;
REVOKE ALL ON FUNCTION public.is_active_tenant_member(uuid, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.is_active_tenant_member(uuid, text)
  TO saada_app_runtime;

-- Replace baseline policies with active-membership-aware versions.
DROP POLICY IF EXISTS tenant_memberships_isolation ON public.tenant_memberships;
CREATE POLICY tenant_memberships_isolation ON public.tenant_memberships
  USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
         AND subject_id = current_setting('app.subject_id', true)
         AND active IS TRUE)
  WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
              AND subject_id = current_setting('app.subject_id', true)
              AND active IS TRUE);

DROP POLICY IF EXISTS tasks_tenant_isolation ON public.tasks;
CREATE POLICY tasks_tenant_isolation ON public.tasks
  USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
         AND owner_subject = current_setting('app.subject_id', true)
         AND public.is_active_tenant_member(tenant_id, owner_subject))
  WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
              AND owner_subject = current_setting('app.subject_id', true)
              AND public.is_active_tenant_member(tenant_id, owner_subject));

DROP POLICY IF EXISTS audit_tenant_isolation ON public.audit_outbox;
CREATE POLICY audit_tenant_isolation ON public.audit_outbox
  USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
         AND public.is_active_tenant_member(tenant_id, actor_subject))
  WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
              AND public.is_active_tenant_member(tenant_id, actor_subject));

DROP POLICY IF EXISTS idempotency_tenant_isolation ON public.idempotency_keys;
CREATE POLICY idempotency_tenant_isolation ON public.idempotency_keys
  USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
         AND subject_id = current_setting('app.subject_id', true)
         AND public.is_active_tenant_member(tenant_id, subject_id))
  WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
              AND subject_id = current_setting('app.subject_id', true)
              AND public.is_active_tenant_member(tenant_id, subject_id));

CREATE OR REPLACE FUNCTION public.resolve_active_membership(
  p_tenant_external_key text,
  p_verified_subject text
)
RETURNS TABLE (tenant_id uuid, role text)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog
AS $function$
  SELECT t.id, m.role
  FROM public.tenants AS t
  JOIN public.tenant_memberships AS m ON m.tenant_id = t.id
  WHERE t.external_key = p_tenant_external_key
    AND m.subject_id = p_verified_subject
    AND m.active IS TRUE
    AND p_tenant_external_key IS NOT NULL
    AND length(p_tenant_external_key) BETWEEN 1 AND 256
    AND p_verified_subject IS NOT NULL
    AND length(p_verified_subject) BETWEEN 1 AND 256
$function$;

ALTER FUNCTION public.resolve_active_membership(text, text)
  OWNER TO saada_membership_fn_owner;
REVOKE ALL ON FUNCTION public.resolve_active_membership(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.resolve_active_membership(text, text)
  TO saada_membership_resolver;

-- Runtime and resolver receive no direct membership-table read privileges.
REVOKE ALL ON TABLE public.tenant_memberships FROM saada_app_runtime;
REVOKE ALL ON TABLE public.tenant_memberships FROM saada_membership_resolver;
REVOKE ALL ON FUNCTION public.resolve_active_membership(text, text) FROM saada_app_runtime;

-- Runtime receives only the DML required by the current PostgreSQL repository.
-- RLS remains mandatory; the role is neither table owner nor BYPASSRLS.
GRANT SELECT, INSERT ON TABLE public.tasks TO saada_app_runtime;
GRANT SELECT, INSERT, UPDATE ON TABLE public.idempotency_keys TO saada_app_runtime;
GRANT INSERT ON TABLE public.audit_outbox TO saada_app_runtime;
GRANT USAGE, SELECT ON SEQUENCE public.audit_outbox_id_seq TO saada_app_runtime;

-- These service roles are intentionally NOLOGIN groups. Bind dedicated LOGIN
-- identities to them only in a separately reviewed deployment procedure.
