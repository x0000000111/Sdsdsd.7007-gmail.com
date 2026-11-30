"""Tests for the trusted identity boundary and fail-closed RBAC."""

import unittest

from saada.identity import (
    Principal,
    TokenVerificationError,
    authenticate_bearer,
    authorize,
)


class FakeVerifier:
    def __init__(self, claims=None, error=None):
        self.claims = claims or {}
        self.error = error

    def verify(self, token):
        if self.error:
            raise self.error
        if token != "valid-test-token":
            raise ValueError("invalid test token")
        return self.claims


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.claims = {
            "iss": "https://issuer.example",
            "sub": "opaque-user-123",
            "aud": ["saada-api"],
            "email": "untrusted-profile@example.com",
        }

    def test_authentication_returns_only_minimal_verified_identity(self):
        principal = authenticate_bearer(
            "Bearer valid-test-token",
            verifier=FakeVerifier(self.claims),
            expected_issuer="https://issuer.example",
            expected_audience="saada-api",
        )
        self.assertEqual(
            principal,
            Principal("https://issuer.example", "opaque-user-123", "saada-api"),
        )
        self.assertFalse(hasattr(principal, "email"))

    def test_wrong_scheme_and_missing_token_are_rejected(self):
        for header in ("Basic abc", "Bearer ", "", "token"):
            with self.subTest(header=header):
                with self.assertRaises(TokenVerificationError):
                    authenticate_bearer(
                        header,
                        verifier=FakeVerifier(self.claims),
                        expected_issuer="https://issuer.example",
                        expected_audience="saada-api",
                    )

    def test_verifier_failure_fails_closed(self):
        with self.assertRaises(TokenVerificationError):
            authenticate_bearer(
                "Bearer invalid",
                verifier=FakeVerifier(error=RuntimeError("provider unavailable")),
                expected_issuer="https://issuer.example",
                expected_audience="saada-api",
            )

    def test_issuer_subject_and_audience_are_required(self):
        invalid_claim_sets = [
            {**self.claims, "iss": "https://attacker.example"},
            {**self.claims, "sub": ""},
            {**self.claims, "aud": ["other-api"]},
            {key: value for key, value in self.claims.items() if key != "sub"},
        ]
        for claims in invalid_claim_sets:
            with self.subTest(claims=claims):
                with self.assertRaises(TokenVerificationError):
                    authenticate_bearer(
                        "Bearer valid-test-token",
                        verifier=FakeVerifier(claims),
                        expected_issuer="https://issuer.example",
                        expected_audience="saada-api",
                    )

    def test_role_permissions_are_explicit_and_fail_closed(self):
        principal = Principal("https://issuer.example", "subject-1", "saada-api")
        self.assertTrue(authorize(principal, role="reader", action="task.read").allowed)
        self.assertFalse(authorize(principal, role="reader", action="task.create").allowed)
        self.assertFalse(authorize(principal, role="owner", action="cloud.iam.admin").allowed)
        self.assertFalse(authorize(None, role="operator", action="task.read").allowed)
        self.assertFalse(authorize(principal, role=None, action="task.read").allowed)

    def test_email_is_not_used_to_grant_roles(self):
        principal = Principal("https://issuer.example", "subject-1", "saada-api")
        # Profile attributes are intentionally absent from Principal and cannot
        # be passed as a role or used as an authorization shortcut.
        self.assertFalse(authorize(principal, role="admin@example.com", action="cloud.iam.admin").allowed)


if __name__ == "__main__":
    unittest.main()
