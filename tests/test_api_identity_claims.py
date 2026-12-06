import io
import json
import unittest

from saada.api import SaadaApplication
from saada.audit import AuditLog
from saada.storage import TaskRepository


PROJECT = "saada-identity-test"


class StubVerifier:
    def __init__(self, claims=None, error=None):
        self.claims = claims
        self.error = error

    def verify(self, token):
        if self.error:
            raise self.error
        return self.claims


def invoke(app, token="test-token"):
    environ = {
        "REQUEST_METHOD": "GET",
        "PATH_INFO": "/v1/tasks",
        "HTTP_AUTHORIZATION": "Bearer " + token,
        "CONTENT_LENGTH": "0",
        "wsgi.input": io.BytesIO(b""),
    }
    captured = {}

    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = dict(headers)

    body = b"".join(app(environ, start_response))
    return captured["status"], json.loads(body.decode("utf-8"))


class IdentityClaimBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.repository = TaskRepository()
        self.audit = AuditLog()
        self.valid_claims = {
            "iss": "https://securetoken.google.com/" + PROJECT,
            "aud": PROJECT,
            "sub": "subject-1",
            "saada_role": "reader",
        }

    def tearDown(self):
        self.audit.close()
        self.repository.close()

    def app(self, claims=None, error=None):
        return SaadaApplication(
            self.repository,
            StubVerifier(self.valid_claims if claims is None else claims, error),
            PROJECT,
            self.audit,
        )

    def test_verifier_exception_is_unauthorized(self):
        status, payload = invoke(self.app(error=RuntimeError("verification failed")))
        self.assertTrue(status.startswith("401"))
        self.assertEqual(payload["error"], "invalid_identity")

    def test_non_mapping_claims_are_unauthorized(self):
        status, payload = invoke(self.app(claims=["not", "claims"]))
        self.assertTrue(status.startswith("401"))
        self.assertEqual(payload["error"], "invalid_identity")

    def test_wrong_issuer_is_unauthorized(self):
        claims = dict(self.valid_claims, iss="https://attacker.invalid/project")
        status, payload = invoke(self.app(claims=claims))
        self.assertTrue(status.startswith("401"))
        self.assertEqual(payload["error"], "identity_claims_invalid")

    def test_wrong_audience_is_unauthorized(self):
        claims = dict(self.valid_claims, aud="another-project")
        status, payload = invoke(self.app(claims=claims))
        self.assertTrue(status.startswith("401"))
        self.assertEqual(payload["error"], "identity_claims_invalid")

    def test_empty_or_non_string_subject_is_unauthorized(self):
        for subject in ("", "   ", None, 123):
            with self.subTest(subject=subject):
                claims = dict(self.valid_claims, sub=subject)
                status, payload = invoke(self.app(claims=claims))
                self.assertTrue(status.startswith("401"))
                self.assertEqual(payload["error"], "identity_claims_invalid")

    def test_unknown_role_is_forbidden(self):
        claims = dict(self.valid_claims, saada_role="admin")
        status, payload = invoke(self.app(claims=claims))
        self.assertTrue(status.startswith("403"))
        self.assertEqual(payload["error"], "role_denied")

    def test_valid_identity_can_only_list_own_tasks(self):
        status, payload = invoke(self.app())
        self.assertTrue(status.startswith("200"))
        self.assertEqual(payload["tasks"], [])


if __name__ == "__main__":
    unittest.main()
