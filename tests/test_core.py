"""Tests for the dependency-free SAADA core."""

import unittest

from saada import ServiceStatus, get_status
from saada.core import status_payload


class CoreStatusTests(unittest.TestCase):
    def test_status_has_expected_identity(self):
        status = get_status()
        self.assertIsInstance(status, ServiceStatus)
        self.assertEqual(status.name, "SAADA")
        self.assertEqual(status.version, "0.1.0")
        self.assertEqual(status.state, "foundation")

    def test_status_is_deterministic_and_declares_only_implemented_capability(self):
        self.assertEqual(get_status(), get_status())
        self.assertEqual(get_status().capabilities, ("status",))

    def test_payload_is_json_compatible(self):
        payload = status_payload()
        self.assertEqual(payload["name"], "SAADA")
        self.assertEqual(payload["capabilities"], ["status"])
        self.assertIsInstance(payload["capabilities"], list)
        self.assertNotIn("token", payload)
        self.assertNotIn("secret", payload)


if __name__ == "__main__":
    unittest.main()
