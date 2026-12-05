-- SAADA transactional audit-outbox delivery lifecycle.
-- Apply only to an isolated/reviewed PostgreSQL database with migration identity.

ALTER TABLE public.audit_outbox
  ADD COLUMN IF NOT EXISTS max_delivery_attempts smallint NOT NULL DEFAULT 8,
  ADD COLUMN IF NOT EXISTS next_attempt_at timestamptz NOT NULL DEFAULT now(),
  ADD COLUMN IF NOT EXISTS locked_at timestamptz,
  ADD COLUMN IF NOT EXISTS locked_by text,
  ADD COLUMN IF NOT EXISTS last_error text,
  ADD COLUMN IF NOT EXISTS dead_lettered_at timestamptz;

DO $constraints$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_constraint
    WHERE conname = 'audit_outbox_max_attempts_range'
      AND conrelid = 'public.audit_outbox'::regclass
  ) THEN
    ALTER TABLE public.audit_outbox
      ADD CONSTRAINT audit_outbox_max_attempts_range
      CHECK (max_delivery_attempts BETWEEN 1 AND 20);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_constraint
    WHERE conname = 'audit_outbox_lock_pair'
      AND conrelid = 'public.audit_outbox'::regclass
  ) THEN
    ALTER TABLE public.audit_outbox
      ADD CONSTRAINT audit_outbox_lock_pair
      CHECK ((locked_at IS NULL) = (locked_by IS NULL));
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM pg_catalog.pg_constraint
    WHERE conname = 'audit_outbox_delivery_terminal_state'
      AND conrelid = 'public.audit_outbox'::regclass
  ) THEN
    ALTER TABLE public.audit_outbox
      ADD CONSTRAINT audit_outbox_delivery_terminal_state
      CHECK (NOT (delivered_at IS NOT NULL AND dead_lettered_at IS NOT NULL));
  END IF;
END
$constraints$;

CREATE INDEX IF NOT EXISTS audit_outbox_ready_idx
  ON public.audit_outbox (next_attempt_at, occurred_at, id)
  WHERE delivered_at IS NULL AND dead_lettered_at IS NULL;

CREATE INDEX IF NOT EXISTS audit_outbox_expired_lease_idx
  ON public.audit_outbox (locked_at, id)
  WHERE delivered_at IS NULL AND dead_lettered_at IS NULL AND locked_at IS NOT NULL;

GRANT USAGE ON SCHEMA public TO saada_audit_publisher;

-- The publisher may read/update only the outbox table. It receives no task,
-- membership, tenant, sequence, INSERT, DELETE, or schema privileges.
GRANT SELECT ON TABLE public.audit_outbox TO saada_audit_publisher;
GRANT UPDATE (
  delivery_attempts, next_attempt_at, locked_at, locked_by,
  last_error, delivered_at, dead_lettered_at
) ON TABLE public.audit_outbox TO saada_audit_publisher;

DROP POLICY IF EXISTS audit_outbox_publisher_access ON public.audit_outbox;
CREATE POLICY audit_outbox_publisher_access ON public.audit_outbox
  FOR ALL TO saada_audit_publisher
  USING (true)
  WITH CHECK (true);

-- Keep publisher access limited to delivery-state columns.
REVOKE INSERT, DELETE ON TABLE public.audit_outbox FROM saada_audit_publisher;
