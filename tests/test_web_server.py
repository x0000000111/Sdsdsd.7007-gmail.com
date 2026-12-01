"""Tests for the allowlisted local dashboard WSGI wrapper."""
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from saada.web import LocalDashboard, _ASSET_ROOT


class LocalDashboardTests(unittest.TestCase):
    def setUp(self):
        self.forwarded = []
        def api(environ, start_response):
            self.forwarded.append((environ["REQUEST_METHOD"], environ["PATH_INFO"]))
            body = b'{"status":"ok"}'
            start_response("200 OK", [("Content-Type", "application/json")])
            return [body]
        self.app = LocalDashboard(api)

    def request(self, method, path):
        captured = {}
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "wsgi.input": io.BytesIO(b""),
        }
        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)
        captured["body"] = b"".join(self.app(environ, start_response))
        return captured

    def test_serves_only_allowlisted_dashboard_assets(self):
        for path, content_type in (
            ("/", "text/html; charset=utf-8"),
            ("/index.html", "text/html; charset=utf-8"),
            ("/styles.css", "text/css; charset=utf-8"),
            ("/app.js", "text/javascript; charset=utf-8"),
        ):
            with self.subTest(path=path):
                response = self.request("GET", path)
                self.assertEqual(response["status"], "200 OK")
                self.assertEqual(response["headers"]["Content-Type"], content_type)
                self.assertGreater(len(response["body"]), 0)
                self.assertEqual(response["headers"]["Cache-Control"], "no-store")

    def test_static_responses_include_security_headers(self):
        response = self.request("GET", "/")
        self.assertEqual(response["headers"]["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["headers"]["X-Frame-Options"], "DENY")
        self.assertIn("default-src 'self'", response["headers"]["Content-Security-Policy"])
        self.assertEqual(response["headers"]["Referrer-Policy"], "no-referrer")

    def test_head_returns_headers_without_body(self):
        response = self.request("HEAD", "/")
        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(response["body"], b"")
        self.assertGreater(int(response["headers"]["Content-Length"]), 0)

    def test_static_assets_reject_non_get_methods(self):
        response = self.request("POST", "/")
        self.assertEqual(response["status"], "405 Method Not Allowed")
        self.assertEqual(response["headers"]["Allow"], "GET, HEAD")

    def test_api_routes_are_forwarded_unchanged(self):
        response = self.request("GET", "/v1/tasks")
        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(self.forwarded, [("GET", "/v1/tasks")])

    def test_unknown_paths_are_forwarded_not_treated_as_filesystem_paths(self):
        response = self.request("GET", "/../../etc/passwd")
        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(self.forwarded, [("GET", "/../../etc/passwd")])


    def test_symlinked_asset_root_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            real = root / "real"
            real.mkdir()
            (real / "index.html").write_text("must not be served", encoding="utf-8")
            link = root / "web-link"
            link.symlink_to(real, target_is_directory=True)
            with patch("saada.web._ASSET_ROOT", link):
                response = self.request("GET", "/")
            self.assertEqual(response["status"], "404 Not Found")
            self.assertNotIn(b"must not be served", response["body"])

    def test_symlinked_asset_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            outside = root / "outside.html"
            outside.write_text("must not be served", encoding="utf-8")
            (root / "index.html").symlink_to(outside)
            with patch("saada.web._ASSET_ROOT", root):
                response = self.request("GET", "/")
            self.assertEqual(response["status"], "404 Not Found")
            self.assertNotIn(b"must not be served", response["body"])

if __name__ == "__main__":
    unittest.main()
