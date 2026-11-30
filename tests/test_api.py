"""WSGI tests for SAADA's local task API."""

import io
import json
import unittest

from saada.api import create_app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(":memory:", "t" * 40)

    def tearDown(self):
        self.app.repository.close()

    def request(self, method, path, data=None, token="t" * 40):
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

    def test_health_is_public_and_reports_core_status(self):
        response = self.request("GET", "/health", token="")
        self.assertTrue(response["status"].startswith("200"))
        self.assertEqual(response["body"]["name"], "SAADA")

    def test_tasks_require_authentication(self):
        response = self.request("GET", "/v1/tasks", token="")
        self.assertTrue(response["status"].startswith("401"))

    def test_create_list_read_and_transition(self):
        created = self.request("POST", "/v1/tasks", {
            "task_id": "api-1", "title": "API task", "priority": 4
        })
        self.assertTrue(created["status"].startswith("201"))
        self.assertEqual(created["body"]["state"], "pending")
        listed = self.request("GET", "/v1/tasks")
        self.assertEqual(len(listed["body"]["items"]), 1)
        read = self.request("GET", "/v1/tasks/api-1")
        self.assertEqual(read["body"]["title"], "API task")
        changed = self.request("POST", "/v1/tasks/api-1/transitions", {"state": "in_progress"})
        self.assertEqual(changed["body"]["state"], "in_progress")

    def test_rejects_unknown_fields_and_invalid_transitions(self):
        unknown = self.request("POST", "/v1/tasks", {
            "task_id": "api-2", "title": "Bad", "admin": True
        })
        self.assertTrue(unknown["status"].startswith("400"))
        self.request("POST", "/v1/tasks", {"task_id": "api-3", "title": "State"})
        invalid = self.request("POST", "/v1/tasks/api-3/transitions", {"state": "completed"})
        self.assertTrue(invalid["status"].startswith("400"))

    def test_missing_task_and_unknown_route(self):
        missing = self.request("GET", "/v1/tasks/nope")
        self.assertTrue(missing["status"].startswith("404"))
        unknown = self.request("GET", "/nope")
        self.assertTrue(unknown["status"].startswith("404"))

    def test_invalid_token_is_rejected(self):
        response = self.request("GET", "/v1/tasks", token="x" * 40)
        self.assertTrue(response["status"].startswith("401"))

    def test_json_content_type_and_body_limits_are_enforced(self):
        raw = b'{"task_id":"bad","title":"Bad"}'
        environ = {
            "REQUEST_METHOD": "POST", "PATH_INFO": "/v1/tasks",
            "CONTENT_TYPE": "text/plain", "CONTENT_LENGTH": str(len(raw)),
            "wsgi.input": io.BytesIO(raw), "HTTP_AUTHORIZATION": "Bearer " + "t" * 40,
        }
        captured = {}
        def start_response(status, headers):
            captured["status"] = status
        b"".join(self.app(environ, start_response))
        self.assertTrue(captured["status"].startswith("400"))

        oversized = b"x" * (16 * 1024 + 1)
        environ["CONTENT_TYPE"] = "application/json"
        environ["CONTENT_LENGTH"] = str(len(oversized))
        environ["wsgi.input"] = io.BytesIO(oversized)
        b"".join(self.app(environ, start_response))
        self.assertTrue(captured["status"].startswith("400"))

    def test_token_length_is_enforced(self):
        with self.assertRaises(ValueError):
            create_app(":memory:", "short")


if __name__ == "__main__":
    unittest.main()
