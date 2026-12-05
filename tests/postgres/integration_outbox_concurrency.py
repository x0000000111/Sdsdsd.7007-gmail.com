"""Real two-connection claim test; run only after migrations on disposable PostgreSQL."""
import os
import threading
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor

import psycopg

from saada.postgres import PostgresAuditOutboxRepository


class AuditOutboxConcurrencyIntegrationTests(unittest.TestCase):
    def test_two_workers_never_claim_the_same_event(self):
        dsn = os.environ["SAADA_TEST_DATABASE_URL"]
        tenant_id = uuid.uuid4()
        event_ids = [uuid.uuid4() for _ in range(24)]
        with psycopg.connect(dsn) as connection:
            connection.execute(
                "INSERT INTO public.tenants (id, external_key, display_name) VALUES (%s, %s, %s)",
                (tenant_id, "concurrency-" + str(tenant_id), "Concurrency integration test"),
            )
            connection.cursor().executemany(
                """INSERT INTO public.audit_outbox
                   (event_id, tenant_id, actor_subject, action, resource_type,
                    resource_id, outcome, request_id, metadata)
                   VALUES (%s, %s, 'integration-actor', 'test', 'test', %s,
                           'succeeded', %s, '{}'::jsonb)""",
                [
                    (event_id, tenant_id, str(event_id), "request-" + str(event_id))
                    for event_id in event_ids
                ],
            )

        repository = PostgresAuditOutboxRepository(
            lambda: psycopg.connect(dsn), max_batch_size=100
        )
        barrier = threading.Barrier(2)

        def claim(worker_id):
            barrier.wait(timeout=15)
            return repository.claim_batch(worker_id, limit=24, lease_seconds=120)

        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(claim, "concurrency-worker-a")
                second = pool.submit(claim, "concurrency-worker-b")
                claimed_a = {row["event_id"] for row in first.result(timeout=30)}
                claimed_b = {row["event_id"] for row in second.result(timeout=30)}

            self.assertFalse(claimed_a.intersection(claimed_b))
            self.assertEqual(claimed_a.union(claimed_b), {str(item) for item in event_ids})
        finally:
            with psycopg.connect(dsn) as connection:
                connection.execute(
                    "DELETE FROM public.audit_outbox WHERE tenant_id = %s", (tenant_id,)
                )
                connection.execute(
                    "DELETE FROM public.tenants WHERE id = %s", (tenant_id,)
                )


if __name__ == "__main__":
    unittest.main()
