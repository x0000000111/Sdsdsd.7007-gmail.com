-- Run with psql against a disposable database after migrations 0001 and 0002.
-- The executing test identity must be able to SET ROLE to the NOLOGIN test role.
BEGIN;

INSERT INTO public.tenants (id, external_key, display_name)
VALUES ('10000000-0000-4000-8000-000000000001', 'saada-test-tenant-a', 'Test tenant A');

INSERT INTO public.tenant_memberships (tenant_id, subject_id, role, active)
VALUES
 ('10000000-0000-4000-8000-000000000001', 'verified-subject-a', 'operator', true),
 ('10000000-0000-4000-8000-000000000001', 'disabled-subject', 'operator', false);

SET LOCAL ROLE saada_membership_resolver;

DO $test$
DECLARE
  found_count integer;
  found_role text;
BEGIN
  SELECT count(*), max(role) INTO found_count, found_role
  FROM public.resolve_active_membership('saada-test-tenant-a', 'verified-subject-a');
  IF found_count <> 1 OR found_role <> 'operator' THEN
    RAISE EXCEPTION 'active membership lookup failed';
  END IF;

  SELECT count(*) INTO found_count
  FROM public.resolve_active_membership('saada-test-tenant-a', 'disabled-subject');
  IF found_count <> 0 THEN
    RAISE EXCEPTION 'inactive membership was returned';
  END IF;

  SELECT count(*) INTO found_count
  FROM public.resolve_active_membership('saada-test-tenant-a', 'unrelated-subject');
  IF found_count <> 0 THEN
    RAISE EXCEPTION 'unrelated subject membership was returned';
  END IF;

  BEGIN
    EXECUTE 'SELECT 1 FROM public.tenant_memberships LIMIT 1';
    RAISE EXCEPTION 'resolver unexpectedly has direct membership-table access';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END
$test$;

ROLLBACK;
