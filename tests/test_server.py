"""Tests for the local development server safety boundary."""

import os
import unittest
from unittest.mock import patch

from saada.server import main


class ServerSafetyTests(unittest.TestCase):
    def test_non_loopback_bind_addresses_are_rejected_before_startup(self):
        with patch.dict(os.environ, {"SAADA_HOST": "0.0.0.0"}):
            with self.assertRaisesRegex(SystemExit, "must remain 127.0.0.1"):
                main()

    def test_private_lan_bind_addresses_are_rejected(self):
        with patch.dict(os.environ, {"SAADA_HOST": "192.168.1.10"}):
            with self.assertRaisesRegex(SystemExit, "must remain 127.0.0.1"):
                main()


if __name__ == "__main__":
    unittest.main()
