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

RESET ROLE;
INSERT INTO public.tasks (id, tenant_id, owner_subject, title)
VALUES ('20000000-0000-4000-8000-000000000001',
        '10000000-0000-4000-8000-000000000001',
        'disabled-subject', 'Must be hidden after revocation');

SET LOCAL ROLE saada_app_runtime;
SELECT set_config('app.tenant_id', '10000000-0000-4000-8000-000000000001', true);
SELECT set_config('app.subject_id', 'disabled-subject', true);

DO $rls$
DECLARE
  visible_count integer;
BEGIN
  SELECT count(*) INTO visible_count
  FROM public.tasks
  WHERE owner_subject = 'disabled-subject';
  IF visible_count <> 0 THEN
    RAISE EXCEPTION 'inactive membership can still read tasks through RLS';
  END IF;

  BEGIN
    INSERT INTO public.tasks (tenant_id, owner_subject, title)
    VALUES ('10000000-0000-4000-8000-000000000001',
            'disabled-subject', 'Must be rejected');
    RAISE EXCEPTION 'inactive membership unexpectedly inserted a task';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END
$rls$;

ROLLBACK;
