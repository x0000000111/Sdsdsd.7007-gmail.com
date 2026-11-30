"""WSGI integration tests for Identity Platform mode without live credentials."""
import io
import json
import unittest
from saada.api import SaadaApplication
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

class IdentityApiTests(unittest.TestCase):
    def setUp(self):
        self.repository = TaskRepository(":memory:")
        self.app = SaadaApplication(self.repository, identity_verifier=FakeVerifiedToken("operator"), identity_project_id="test-project")
    def tearDown(self):
        self.repository.close()
    def request(self, method, path, data=None, token="verified-test-token"):
        raw = b"" if data is None else json.dumps(data).encode()
        environ = {"REQUEST_METHOD":method,"PATH_INFO":path,"CONTENT_TYPE":"application/json","CONTENT_LENGTH":str(len(raw)),"wsgi.input":io.BytesIO(raw),"HTTP_AUTHORIZATION":f"Bearer {token}" if token else ""}
        captured = {}
        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)
        body = b"".join(self.app(environ, start_response))
        captured["body"] = json.loads(body.decode())
        return captured
    def test_operator_can_create_task(self):
        r=self.request("POST","/v1/tasks",{"task_id":"idp-1","title":"Verified"})
        self.assertTrue(r["status"].startswith("201"))
    def test_invalid_token_rejected(self):
        self.assertTrue(self.request("GET","/v1/tasks",token="forged").get("status","").startswith("401"))
    def test_reader_cannot_create(self):
        self.app._identity_verifier=FakeVerifiedToken("reader")
        r=self.request("POST","/v1/tasks",{"task_id":"idp-2","title":"Denied"})
        self.assertTrue(r["status"].startswith("403"))
    def test_unknown_role_denied(self):
        self.app._identity_verifier=FakeVerifiedToken("owner")
        self.assertTrue(self.request("GET","/v1/tasks")["status"].startswith("403"))
    def test_body_cannot_override_verified_role(self):
        r=self.request("POST","/v1/tasks",{"task_id":"idp-3","title":"Forged","saada_role":"owner"})
        self.assertTrue(r["status"].startswith("400"))

if __name__ == "__main__":
    unittest.main()
