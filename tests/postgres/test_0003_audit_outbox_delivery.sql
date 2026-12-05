-- Run after migrations 0001, 0002 and 0003 against a disposable PostgreSQL DB.
BEGIN;

INSERT INTO public.tenants (id, external_key, display_name)
VALUES
 ('30000000-0000-4000-8000-000000000001', 'saada-outbox-test-a', 'Outbox tenant A'),
 ('30000000-0000-4000-8000-000000000002', 'saada-outbox-test-b', 'Outbox tenant B');

INSERT INTO public.audit_outbox
  (event_id, tenant_id, actor_subject, action, resource_type, resource_id,
   outcome, request_id, metadata)
VALUES
 ('40000000-0000-4000-8000-000000000001',
  '30000000-0000-4000-8000-000000000001',
  'actor-a', 'create_task', 'task', 'task-a', 'succeeded', 'request-a', '{}'::jsonb),
 ('40000000-0000-4000-8000-000000000002',
  '30000000-0000-4000-8000-000000000002',
  'actor-b', 'create_task', 'task', 'task-b', 'succeeded', 'request-b', '{}'::jsonb);

SET LOCAL ROLE saada_audit_publisher;

DO $publisher$
DECLARE
  visible_count integer;
  changed_count integer;
BEGIN
  SELECT count(*) INTO visible_count FROM public.audit_outbox;
  IF visible_count <> 2 THEN
    RAISE EXCEPTION 'publisher cannot read all pending tenant events';
  END IF;

  BEGIN
    PERFORM 1 FROM public.tasks LIMIT 1;
    RAISE EXCEPTION 'publisher unexpectedly has task-table access';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;

  BEGIN
    UPDATE public.audit_outbox SET action = 'tampered'
    WHERE event_id = '40000000-0000-4000-8000-000000000001';
    RAISE EXCEPTION 'publisher unexpectedly can modify audit event content';
  EXCEPTION WHEN insufficient_privilege THEN
    NULL;
  END;

  WITH candidates AS (
    SELECT id FROM public.audit_outbox
    WHERE delivered_at IS NULL AND dead_lettered_at IS NULL
      AND next_attempt_at <= now()
      AND delivery_attempts < max_delivery_attempts
    ORDER BY occurred_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 1
  )
  UPDATE public.audit_outbox AS event
  SET delivery_attempts = event.delivery_attempts + 1,
      locked_at = now(), locked_by = 'sql-test-worker'
  FROM candidates
  WHERE event.id = candidates.id;

  UPDATE public.audit_outbox
  SET delivered_at = now(), locked_at = NULL, locked_by = NULL
  WHERE event_id = '40000000-0000-4000-8000-000000000001'
    AND locked_by = 'sql-test-worker';
  GET DIAGNOSTICS changed_count = ROW_COUNT;
  IF changed_count <> 1 THEN
    RAISE EXCEPTION 'publisher could not acknowledge its leased event';
  END IF;

  UPDATE public.audit_outbox
  SET delivery_attempts = max_delivery_attempts,
      locked_at = NULL, locked_by = NULL
  WHERE event_id = '40000000-0000-4000-8000-000000000002';

  UPDATE public.audit_outbox
  SET dead_lettered_at = now()
  WHERE event_id = '40000000-0000-4000-8000-000000000002'
    AND delivered_at IS NULL AND dead_lettered_at IS NULL
    AND delivery_attempts >= max_delivery_attempts
    AND locked_at IS NULL;
  GET DIAGNOSTICS changed_count = ROW_COUNT;
  IF changed_count <> 1 THEN
    RAISE EXCEPTION 'exhausted event was not moved to dead letter state';
  END IF;
END
$publisher$;

ROLLBACK;
