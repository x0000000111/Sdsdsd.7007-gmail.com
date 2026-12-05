"""WSGI integration tests for Identity Platform mode without live credentials."""

import io
import json
import unittest

from saada.api import SaadaApplication
from saada.audit import AuditLog
from saada.storage import TaskRepository


class FakeVerifiedToken:
    def __init__(self, role):
        self.role = role

    def verify(self, token):
        if token != "verified-test-token":
            raise ValueError("invalid token")
        return {
            "iss": "https://securetoken.google.com/test-project",
            "aud": "test-project",
            "sub": "stable-user-123",
            "saada_role": self.role,
        }


class FakeMembershipResolver:
    def __init__(self, role):
        self.role = role

    def resolve_active_membership(self, tenant_external_key, verified_subject):
        if self.role == "missing":
            return None
        return {"tenant_id": "10000000-0000-4000-8000-000000000001",
                "role": self.role}


class IdentityApiTests(unittest.TestCase):
    def setUp(self):
        self.repository = TaskRepository(":memory:")
        self.audit = AuditLog()
        self.membership = FakeMembershipResolver("operator")
        self.app = SaadaApplication(
            self.repository,
            identity_verifier=FakeVerifiedToken("operator"),
            identity_project_id="test-project",
            audit_log=self.audit,
            membership_resolver=self.membership,
            identity_tenant_key="test-tenant",
        )

    def tearDown(self):
        self.audit.close()
        self.repository.close()

    def request(self, method, path, data=None, token="verified-test-token"):
        raw = b"" if data is None else json.dumps(data).encode()
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "CONTENT_TYPE": "application/json",
            "CONTENT_LENGTH": str(len(raw)),
            "wsgi.input": io.BytesIO(raw),
            "HTTP_AUTHORIZATION": f"Bearer {token}" if token else "",
        }
        captured = {}

        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)

        body = b"".join(self.app(environ, start_response))
        captured["body"] = json.loads(body.decode())
        return captured

    def test_identity_platform_operator_can_create_task(self):
        response = self.request(
            "POST", "/v1/tasks", {"task_id": "idp-1", "title": "Verified user task"}
        )
        self.assertTrue(response["status"].startswith("201"))

    def test_invalid_identity_token_is_rejected(self):
        response = self.request("GET", "/v1/tasks", token="forged-token")
        self.assertTrue(response["status"].startswith("401"))

    def test_verified_reader_cannot_create_task(self):
        self.membership.role = "reader"
        response = self.request(
            "POST", "/v1/tasks", {"task_id": "idp-2", "title": "Denied"}
        )
        self.assertTrue(response["status"].startswith("403"))

    def test_unknown_role_is_denied(self):
        self.membership.role = "owner"
        response = self.request("GET", "/v1/tasks")
        self.assertTrue(response["status"].startswith("403"))

    def test_token_role_claim_is_not_authoritative(self):
        self.app._identity_verifier = FakeVerifiedToken("operator")
        self.membership.role = "reader"
        response = self.request(
            "POST", "/v1/tasks", {"task_id": "role-claim", "title": "Must be denied"}
        )
        self.assertTrue(response["status"].startswith("403"))

    def test_missing_membership_denies_access(self):
        self.membership.role = "missing"
        response = self.request("GET", "/v1/tasks")
        self.assertTrue(response["status"].startswith("403"))

    def test_request_body_cannot_override_verified_role(self):
        response = self.request(
            "POST", "/v1/tasks",
            {"task_id": "idp-3", "title": "Forged", "saada_role": "owner"},
        )
        self.assertTrue(response["status"].startswith("400"))


if __name__ == "__main__":
    unittest.main()
