"""Unit tests for the optional Firebase Admin token verifier."""
import os
import sys
import types
import unittest
from unittest.mock import patch

from saada.firebase_identity import FirebaseAdminTokenVerifier


class FirebaseAdapterTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.claims = {
            "iss": "https://securetoken.google.com/test-project",
            "aud": "test-project",
            "sub": "user-123",
            "saada_role": "reader",
        }
        self.fake_auth = types.ModuleType("firebase_admin.auth")
        self.fake_auth.verify_id_token = self.verify_id_token
        self.fake_admin = types.ModuleType("firebase_admin")
        self.fake_admin.__path__ = []
        self.fake_admin.get_app = self.get_app
        self.fake_admin.initialize_app = self.initialize_app
        self.fake_admin.auth = self.fake_auth

    def verify_id_token(self, token, check_revoked=False):
        self.calls.append((token, check_revoked))
        return self.claims

    def get_app(self):
        raise ValueError("no default app")

    def initialize_app(self, options):
        self.calls.append(("initialize", options))
        return types.SimpleNamespace(project_id=options["projectId"])

    def test_missing_project_is_rejected_before_sdk_import(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "GOOGLE_CLOUD_PROJECT"):
                FirebaseAdminTokenVerifier()

    def test_initializes_explicit_project_and_checks_revocation(self):
        modules = {
            "firebase_admin": self.fake_admin,
            "firebase_admin.auth": self.fake_auth,
        }
        with patch.dict(sys.modules, modules):
            verifier = FirebaseAdminTokenVerifier("test-project")
            result = verifier.verify("signed-token")
        self.assertEqual(result["sub"], "user-123")
        self.assertIn(("signed-token", True), self.calls)
        self.assertIn(("initialize", {"projectId": "test-project"}), self.calls)

    def test_existing_sdk_app_for_different_project_is_rejected(self):
        admin = types.ModuleType("firebase_admin")
        admin.__path__ = []
        admin.get_app = lambda: types.SimpleNamespace(project_id="wrong-project")
        admin.initialize_app = self.initialize_app
        admin.auth = self.fake_auth
        with patch.dict(sys.modules, {
            "firebase_admin": admin,
            "firebase_admin.auth": self.fake_auth,
        }):
            with self.assertRaisesRegex(ValueError, "does not match"):
                FirebaseAdminTokenVerifier("test-project")

    def test_wrong_issuer_audience_or_missing_subject_is_rejected(self):
        with patch.dict(sys.modules, {
            "firebase_admin": self.fake_admin,
            "firebase_admin.auth": self.fake_auth,
        }):
            verifier = FirebaseAdminTokenVerifier("test-project")
            for key, value in (
                ("iss", "https://attacker.example"),
                ("aud", "other-project"),
                ("sub", ""),
            ):
                with self.subTest(key=key):
                    self.claims[key] = value
                    with self.assertRaises(ValueError):
                        verifier.verify("signed-token")
                    self.claims[key] = {
                        "iss": "https://securetoken.google.com/test-project",
                        "aud": "test-project",
                        "sub": "user-123",
                        "saada_role": "reader",
                    }[key]


if __name__ == "__main__":
    unittest.main()
