import io
import json
import unittest

from saada.api import SaadaApplication
from saada.audit import AuditLog
from saada.storage import TaskRepository


class FakeVerifier:
    def __init__(self, claims):
        self.claims = claims

    def verify(self, token):
        if token != "verified-test-token":
            raise ValueError("bad token")
        return self.claims


def call_app(app, method="GET", body=None, token="verified-test-token",
             content_type="application/json", content_length=None, raw_override=None, headers=None):
    raw = raw_override if raw_override is not None else (
        json.dumps(body).encode() if body is not None else b""
    )
    environ = {
        "REQUEST_METHOD": method,
        "PATH_INFO": "/v1/tasks",
        "HTTP_AUTHORIZATION": "Bearer " + token,
        "CONTENT_TYPE": content_type,
        "CONTENT_LENGTH": str(len(raw)) if content_length is None else content_length,
        "wsgi.input": io.BytesIO(raw),
    }
    if headers:
        environ.update(headers)
    captured = {}
    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)
    result = b"".join(app(environ, start_response))
    return captured["status"], json.loads(result.decode()), captured["headers"]


class FakeMembershipResolver:
    def __init__(self, roles):
        self.roles = roles
        self.fail = False

    def resolve_active_membership(self, tenant_external_key, verified_subject):
        if self.fail:
            raise OSError("membership database unavailable")
        role = self.roles.get(verified_subject)
        if role is None:
            return None
        return {"tenant_id": "10000000-0000-4000-8000-000000000001", "role": role}


class FakeAtomicRepository:
    def __init__(self):
        self.calls = []

    def create_task_with_audit(self, **kwargs):
        self.calls.append(kwargs)
        return {"status": 201, "body": {"task": {"id": "task-uuid", "title": kwargs["title"]}},
                "replayed": False}

    def list_for_tenant_owner(self, tenant_id, owner_subject):
        self.calls.append({"tenant_id": tenant_id, "owner_subject": owner_subject})
        return []


class FakePostgresAuditRepository(FakeAtomicRepository):
    def __init__(self):
        super().__init__()
        self.audit_events = []

    def append_audit_event(self, **kwargs):
        self.audit_events.append(kwargs)


class BrokenAuditLog:
    def append(self, **kwargs):
        raise OSError("audit storage unavailable")


class FailAfterAuthorizationAudit:
    def __init__(self):
        self.events = []

    def append(self, **kwargs):
        if self.events:
            raise OSError("audit storage unavailable after operation")
        self.events.append(kwargs)


class ApiSecurityTests(unittest.TestCase):
    def setUp(self):
        self.repo = TaskRepository()
        self.audit = AuditLog()
        self.project = "saada-test-project"
        self.roles = {"user-1": "reader", "user-2": "operator"}
        self.membership = FakeMembershipResolver(self.roles)
        self.claims = {
            "iss": "https://securetoken.google.com/" + self.project,
            "aud": self.project,
            "sub": "user-1",
            "saada_role": "reader",
        }

    def tearDown(self):
        self.audit.close()
        self.repo.close()

    def app(self):
        return SaadaApplication(
            self.repo, FakeVerifier(self.claims), self.project, self.audit,
            membership_resolver=self.membership, identity_tenant_key="saada-test-tenant"
        )

    def test_authenticated_api_actions_are_written_to_audit_log(self):
        audit = AuditLog()
        app = SaadaApplication(self.repo, FakeVerifier(self.claims), self.project, audit, membership_resolver=self.membership, identity_tenant_key="saada-test-tenant")
        status, _, _ = call_app(app)
        self.assertTrue(status.startswith("200"))
        self.roles["user-1"] = "operator"
        status, _, _ = call_app(app, method="POST",
                                body={"task_id": "audited-1", "title": "Audited"})
        self.assertTrue(status.startswith("201"))
        rows = audit.db.execute(
            "SELECT actor, action, outcome FROM audit_events ORDER BY seq"
        ).fetchall()
        self.assertEqual(rows, [
            ("user-1", "list_tasks", "authorized"),
            ("user-1", "list_tasks", "succeeded"),
            ("user-1", "create_task", "authorized"),
            ("user-1", "create_task", "succeeded"),
        ])
        self.assertTrue(audit.verify())
        audit.close()

    def test_audit_failure_after_write_is_not_falsely_recorded_as_failed(self):
        audit = FailAfterAuthorizationAudit()
        app = SaadaApplication(self.repo, FakeVerifier(self.claims), self.project, audit, membership_resolver=self.membership, identity_tenant_key="saada-test-tenant")
        self.roles["user-1"] = "operator"
        status, payload, _ = call_app(
            app, method="POST",
            body={"task_id": "audit-after-write", "title": "Created before audit outage"},
        )
        self.assertTrue(status.startswith("503"))
        self.assertEqual(payload["error"], "audit_unavailable_after_write")
        self.assertEqual(len(self.repo.list_for_owner("user-1")), 1)
        self.assertEqual([event["outcome"] for event in audit.events], ["authorized"])

    def test_missing_audit_log_fails_closed_for_reads_and_writes(self):
        app = SaadaApplication(self.repo, FakeVerifier(self.claims), self.project, membership_resolver=self.membership, identity_tenant_key="saada-test-tenant")
        read_calls = []
        original_list = self.repo.list_for_owner
        self.repo.list_for_owner = lambda owner: (
            read_calls.append(owner), original_list(owner)
        )[1]
        status, payload, _ = call_app(app)
        self.assertTrue(status.startswith("503"))
        self.assertEqual(payload["error"], "audit_unavailable")
        self.assertEqual(read_calls, [])

        self.roles["user-1"] = "operator"
        status, payload, _ = call_app(
            app, method="POST",
            body={"task_id": "no-audit", "title": "Must not be stored"},
        )
        self.assertTrue(status.startswith("503"))
        self.assertEqual(payload["error"], "audit_unavailable")
        self.assertEqual(self.repo.list_for_owner("user-1"), [])

    def test_audit_failure_fails_closed_for_reads_and_writes(self):
        app = SaadaApplication(
            self.repo, FakeVerifier(self.claims), self.project, BrokenAuditLog(), membership_resolver=self.membership, identity_tenant_key="saada-test-tenant"
        )
        status, payload, _ = call_app(app)
        self.assertTrue(status.startswith("503"))
        self.assertEqual(payload["error"], "audit_unavailable")

        self.roles["user-1"] = "operator"
        status, payload, _ = call_app(
            app, method="POST",
            body={"task_id": "must-not-exist", "title": "No write without audit"},
        )
        self.assertTrue(status.startswith("503"))
        self.assertEqual(payload["error"], "audit_unavailable")
        self.assertEqual(self.repo.list_for_owner("user-1"), [])

    def test_tasks_are_isolated_by_verified_subject(self):
        self.roles["user-1"] = "operator"
        status, _, _ = call_app(
            self.app(), method="POST",
            body={"task_id": "tenant-a-task", "title": "Private to user one"},
        )
        self.assertTrue(status.startswith("201"))

        self.claims["sub"] = "user-2"
        status, payload, _ = call_app(self.app())
        self.assertTrue(status.startswith("200"))
        self.assertEqual(payload["tasks"], [])

        self.claims["sub"] = "user-1"
        status, payload, _ = call_app(self.app())
        self.assertTrue(status.startswith("200"))
        self.assertEqual([task["task_id"] for task in payload["tasks"]],
                         ["tenant-a-task"])

    def test_task_ids_are_unique_per_tenant_not_globally(self):
        self.roles["user-1"] = "operator"
        status, _, _ = call_app(
            self.app(), method="POST",
            body={"task_id": "same-id", "title": "User one"},
        )
        self.assertTrue(status.startswith("201"))
        self.claims["sub"] = "user-2"
        status, _, _ = call_app(
            self.app(), method="POST",
            body={"task_id": "same-id", "title": "User two"},
        )
        self.assertTrue(status.startswith("201"))
        status, payload, _ = call_app(self.app())
        self.assertEqual([task["title"] for task in payload["tasks"]], ["User two"])

    def test_client_cannot_choose_task_owner(self):
        self.roles["user-1"] = "operator"
        status, _, _ = call_app(
            self.app(), method="POST",
            body={"task_id": "owned-by-token", "title": "Scoped",
                  "owner_id": "victim", "sub": "victim"},
        )
        self.assertTrue(status.startswith("201"))
        self.claims["sub"] = "victim"
        status, payload, _ = call_app(self.app())
        self.assertTrue(status.startswith("403"))
        self.assertEqual(payload["error"], "active_membership_required")

    def test_token_role_claim_is_ignored_in_favor_of_membership(self):
        self.roles["user-1"] = "reader"
        self.claims["saada_role"] = "operator"
        status, _, _ = call_app(self.app(), method="POST",
                                body={"task_id": "membership-reader", "title": "Denied"})
        self.assertTrue(status.startswith("403"))

    def test_missing_membership_resolver_fails_closed(self):
        app = SaadaApplication(self.repo, FakeVerifier(self.claims), self.project, self.audit)
        status, payload, _ = call_app(app)
        self.assertTrue(status.startswith("503"))
        self.assertEqual(payload["error"], "membership_resolver_unavailable")

    def test_unknown_membership_is_denied(self):
        self.claims["sub"] = "not-a-member"
        status, payload, _ = call_app(self.app())
        self.assertTrue(status.startswith("403"))
        self.assertEqual(payload["error"], "active_membership_required")

    def test_membership_backend_failure_fails_closed(self):
        self.membership.fail = True
        status, payload, _ = call_app(self.app())
        self.assertTrue(status.startswith("503"))
        self.assertEqual(payload["error"], "membership_lookup_unavailable")

    def test_missing_verifier_denies_access(self):
        status, _, _ = call_app(SaadaApplication(self.repo), token="anything")
        self.assertTrue(status.startswith("401"))

    def test_reader_can_list_but_cannot_create(self):
        status, payload, headers = call_app(self.app())
        self.assertTrue(status.startswith("200"))
        self.assertEqual(payload["tasks"], [])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["X-Content-Type-Options"], "nosniff")
        status, _, _ = call_app(self.app(), method="POST",
                                body={"task_id": "t1", "title": "blocked"})
        self.assertTrue(status.startswith("403"))

    def test_operator_can_create_but_cannot_self_assign_role(self):
        self.roles["user-1"] = "operator"
        status, payload, _ = call_app(self.app(), method="POST",
                                      body={"task_id": "t1", "title": "Review"})
        self.assertTrue(status.startswith("201"))
        self.assertEqual(payload["task"]["task_id"], "t1")
        status, payload, _ = call_app(self.app(), method="POST",
                                      body={"task_id": "t2", "title": "Escalate",
                                            "role": "security_reviewer"})
        self.assertTrue(status.startswith("400"))
        self.assertEqual(payload["error"], "role_claim_not_accepted")

    def test_postgres_api_reads_and_denials_use_database_outbox_audit(self):
        repository = FakePostgresAuditRepository()
        self.roles["user-1"] = "reader"
        app = SaadaApplication(
            repository, FakeVerifier(self.claims), self.project,
            membership_resolver=self.membership,
            identity_tenant_key="saada-test-tenant",
        )
        status, payload, _ = call_app(
            app, headers={"HTTP_X_REQUEST_ID": "request-audit-123"}
        )
        self.assertTrue(status.startswith("200"))
        self.assertEqual(payload["tasks"], [])
        self.assertEqual(
            [event["outcome"] for event in repository.audit_events],
            ["authorized", "succeeded"],
        )
        self.assertTrue(all(
            event["tenant_id"] == "10000000-0000-4000-8000-000000000001"
            and event["request_id"] == "request-audit-123"
            for event in repository.audit_events
        ))

        status, _, _ = call_app(app, method="POST", body={"title": "Not allowed"})
        self.assertTrue(status.startswith("403"))
        self.assertEqual(repository.audit_events[-1]["outcome"], "denied")

    def test_postgres_api_uses_membership_tenant_and_idempotency(self):
        repository = FakeAtomicRepository()
        self.roles["user-1"] = "operator"
        app = SaadaApplication(
            repository, FakeVerifier(self.claims), self.project, self.audit,
            membership_resolver=self.membership, identity_tenant_key="saada-test-tenant"
        )
        status, payload, _ = call_app(
            app, method="POST", body={"title": "Atomic task"},
            headers={"HTTP_IDEMPOTENCY_KEY": "idempotency-key-123456",
                     "HTTP_X_REQUEST_ID": "request-123"}
        )
        self.assertTrue(status.startswith("201"))
        self.assertEqual(payload["task"]["id"], "task-uuid")
        self.assertEqual(repository.calls[0]["tenant_id"],
                         "10000000-0000-4000-8000-000000000001")
        self.assertEqual(repository.calls[0]["owner_subject"], "user-1")
        self.assertEqual(repository.calls[0]["idempotency_key"], "idempotency-key-123456")

    def test_postgres_api_requires_idempotency_key(self):
        repository = FakeAtomicRepository()
        self.roles["user-1"] = "operator"
        app = SaadaApplication(
            repository, FakeVerifier(self.claims), self.project, self.audit,
            membership_resolver=self.membership, identity_tenant_key="saada-test-tenant"
        )
        status, payload, _ = call_app(app, method="POST", body={"title": "Atomic task"})
        self.assertTrue(status.startswith("400"))
        self.assertEqual(payload["error"], "idempotency_key_required")
        self.assertEqual(repository.calls, [])

    def test_project_mismatch_denies(self):
        app = SaadaApplication(self.repo, FakeVerifier(self.claims), "another-project", membership_resolver=self.membership, identity_tenant_key="saada-test-tenant")
        status, _, _ = call_app(app)
        self.assertTrue(status.startswith("401"))

    def test_post_requires_json_content_type(self):
        self.roles["user-1"] = "operator"
        status, payload, _ = call_app(self.app(), method="POST",
                                      body={"task_id": "t1", "title": "Review"},
                                      content_type="text/plain")
        self.assertTrue(status.startswith("400"))
        self.assertEqual(payload["error"], "application_json_required")

    def test_malformed_content_length_returns_400_not_server_error(self):
        self.roles["user-1"] = "operator"
        status, payload, _ = call_app(self.app(), method="POST",
                                      body={"task_id": "t1", "title": "Review"},
                                      content_length="not-a-number")
        self.assertTrue(status.startswith("400"))
        self.assertEqual(payload["error"], "invalid_content_length")

    def test_incomplete_body_is_rejected(self):
        self.roles["user-1"] = "operator"
        status, payload, _ = call_app(self.app(), method="POST",
                                      raw_override=b'{"task_id":"t1"',
                                      content_length="30")
        self.assertTrue(status.startswith("400"))
        self.assertEqual(payload["error"], "incomplete_request_body")

    def test_oversized_task_id_is_rejected(self):
        self.roles["user-1"] = "operator"
        status, payload, _ = call_app(self.app(), method="POST",
                                      body={"task_id": "x" * 129, "title": "Review"})
        self.assertTrue(status.startswith("400"))
        self.assertEqual(payload["error"], "invalid_task_id")


if __name__ == "__main__":
    unittest.main()
