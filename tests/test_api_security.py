import io
import json
import unittest

from saada.api import SaadaApplication
from saada.storage import TaskRepository


class FakeVerifier:
    def __init__(self, claims):
        self.claims = claims

    def verify(self, token):
        if token != "verified-test-token":
            raise ValueError("bad token")
        return self.claims


def call_app(app, method="GET", body=None, token="verified-test-token"):
    raw = json.dumps(body).encode() if body is not None else b""
    environ = {
        "REQUEST_METHOD": method,
        "PATH_INFO": "/v1/tasks",
        "HTTP_AUTHORIZATION": "Bearer " + token,
        "CONTENT_LENGTH": str(len(raw)),
        "wsgi.input": io.BytesIO(raw),
    }
    captured = {}
    def start_response(status, headers):
        captured["status"] = status
    result = b"".join(app(environ, start_response))
    return captured["status"], json.loads(result.decode())


class ApiSecurityTests(unittest.TestCase):
    def setUp(self):
        self.repo = TaskRepository()
        self.project = "saada-test-project"
        self.claims = {
            "iss": "https://securetoken.google.com/" + self.project,
            "aud": self.project,
            "sub": "user-1",
            "saada_role": "reader",
        }

    def tearDown(self):
        self.repo.close()

    def test_missing_verifier_denies_access(self):
        status, _ = call_app(SaadaApplication(self.repo), token="anything")
        self.assertTrue(status.startswith("401"))

    def test_reader_can_list_but_cannot_create(self):
        app = SaadaApplication(self.repo, FakeVerifier(self.claims), self.project)
        status, payload = call_app(app)
        self.assertTrue(status.startswith("200"))
        self.assertEqual(payload["tasks"], [])
        status, _ = call_app(app, method="POST",
                             body={"task_id": "t1", "title": "blocked"})
        self.assertTrue(status.startswith("403"))

    def test_operator_can_create_but_cannot_self_assign_role(self):
        self.claims["saada_role"] = "operator"
        app = SaadaApplication(self.repo, FakeVerifier(self.claims), self.project)
        status, payload = call_app(app, method="POST",
                                   body={"task_id": "t1", "title": "Review"})
        self.assertTrue(status.startswith("201"))
        self.assertEqual(payload["task"]["task_id"], "t1")
        status, _ = call_app(app, method="POST",
                             body={"task_id": "t2", "title": "Escalate",
                                   "role": "security_reviewer"})
        self.assertTrue(status.startswith("400"))

    def test_project_mismatch_denies(self):
        app = SaadaApplication(self.repo, FakeVerifier(self.claims), "another-project")
        status, _ = call_app(app)
        self.assertTrue(status.startswith("401"))


if __name__ == "__main__":
    unittest.main()
