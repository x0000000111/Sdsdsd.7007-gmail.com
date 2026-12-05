-- Run with psql against a disposable database after migrations 0001 and 0002.
BEGIN;

INSERT INTO public.tenants (id, external_key, display_name)
VALUES
 ('10000000-0000-4000-8000-000000000001', 'saada-test-tenant-a', 'Test tenant A'),
 ('10000000-0000-4000-8000-000000000002', 'saada-test-tenant-b', 'Test tenant B');

INSERT INTO public.tenant_memberships (tenant_id, subject_id, role, active)
VALUES
 ('10000000-0000-4000-8000-000000000001', 'verified-subject-a', 'operator', true),
 ('10000000-0000-4000-8000-000000000001', 'disabled-subject', 'operator', false),
 ('10000000-0000-4000-8000-000000000002', 'verified-subject-b', 'tenant_admin', true);

DO $roles$
DECLARE
  role_name text;
  can_login boolean;
  is_super boolean;
  bypass_rls boolean;
BEGIN
  FOREACH role_name IN ARRAY ARRAY[
    'saada_membership_fn_owner', 'saada_membership_resolver',
    'saada_app_runtime', 'saada_audit_publisher'
  ] LOOP
    SELECT rolcanlogin, rolsuper, rolbypassrls
      INTO can_login, is_super, bypass_rls
      FROM pg_catalog.pg_roles WHERE rolname = role_name;
    IF can_login OR is_super OR bypass_rls THEN
      RAISE EXCEPTION 'service role has unsafe attributes: %', role_name;
    END IF;
  END LOOP;
END
$roles$;

SET LOCAL ROLE saada_membership_resolver;

DO $resolver$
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

  SELECT count(*) INTO found_count
  FROM public.resolve_active_membership('saada-test-tenant-b', 'verified-subject-b');
  IF found_count <> 1 THEN
    RAISE EXCEPTION 'tenant B membership lookup failed';
  END IF;

  BEGIN
    EXECUTE 'SELECT 1 FROM public.tenant_memberships LIMIT 1';
    RAISE EXCEPTION 'resolver unexpectedly has direct membership-table access';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END
$resolver$;

RESET ROLE;

INSERT INTO public.tasks (id, tenant_id, owner_subject, title)
VALUES
 ('20000000-0000-4000-8000-000000000001',
  '10000000-0000-4000-8000-000000000001',
  'disabled-subject', 'Must be hidden for inactive member'),
 ('20000000-0000-4000-8000-000000000002',
  '10000000-0000-4000-8000-000000000001',
  'verified-subject-a', 'Tenant A task'),
 ('20000000-0000-4000-8000-000000000003',
  '10000000-0000-4000-8000-000000000002',
  'verified-subject-b', 'Tenant B task');

SET LOCAL ROLE saada_app_runtime;
SELECT set_config('app.tenant_id', '10000000-0000-4000-8000-000000000001', true);
SELECT set_config('app.subject_id', 'verified-subject-a', true);

DO $rls$
DECLARE
  visible_count integer;
BEGIN
  SELECT count(*) INTO visible_count FROM public.tasks;
  IF visible_count <> 1 THEN
    RAISE EXCEPTION 'tenant A can see unexpected task rows: %', visible_count;
  END IF;

  SELECT count(*) INTO visible_count FROM public.tasks
  WHERE tenant_id = '10000000-0000-4000-8000-000000000002';
  IF visible_count <> 0 THEN
    RAISE EXCEPTION 'cross-tenant task read was not isolated';
  END IF;

  BEGIN
    INSERT INTO public.tasks (tenant_id, owner_subject, title)
    VALUES ('10000000-0000-4000-8000-000000000002',
            'verified-subject-b', 'Cross-tenant write must fail');
    RAISE EXCEPTION 'cross-tenant task write unexpectedly succeeded';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;

  BEGIN
    PERFORM 1 FROM public.tenant_memberships LIMIT 1;
    RAISE EXCEPTION 'application runtime unexpectedly reads membership table';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;

  BEGIN
    PERFORM 1 FROM public.tenants LIMIT 1;
    RAISE EXCEPTION 'application runtime unexpectedly reads tenant table';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END
$rls$;

RESET ROLE;
UPDATE public.tenant_memberships
SET active = false
WHERE tenant_id = '10000000-0000-4000-8000-000000000001'
  AND subject_id = 'verified-subject-a';

SET LOCAL ROLE saada_app_runtime;
SELECT set_config('app.tenant_id', '10000000-0000-4000-8000-000000000001', true);
SELECT set_config('app.subject_id', 'verified-subject-a', true);

DO $revocation$
DECLARE
  visible_count integer;
BEGIN
  SELECT count(*) INTO visible_count FROM public.tasks;
  IF visible_count <> 0 THEN
    RAISE EXCEPTION 'revoked membership retained task visibility';
  END IF;

  BEGIN
    INSERT INTO public.tasks (tenant_id, owner_subject, title)
    VALUES ('10000000-0000-4000-8000-000000000001',
            'verified-subject-a', 'Revoked member write must fail');
    RAISE EXCEPTION 'revoked membership unexpectedly inserted a task';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;
END
$revocation$;

ROLLBACK;
