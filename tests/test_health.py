"""Tests for read-only SQLite health diagnostics."""

import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from saada.health import check_database


class DatabaseHealthTests(unittest.TestCase):
    def test_reports_healthy_database_without_modifying_it(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "saada.sqlite3"
            with sqlite3.connect(path) as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("PRAGMA user_version=7")
                connection.execute("CREATE TABLE sample (value TEXT)")
                connection.execute("INSERT INTO sample VALUES ('stable')")
            before = hashlib.sha256(path.read_bytes()).hexdigest()

            report = check_database(path)

            after = hashlib.sha256(path.read_bytes()).hexdigest()
            self.assertTrue(report.healthy)
            self.assertEqual(report.integrity_check, "ok")
            self.assertEqual(report.schema_version, 7)
            self.assertGreater(report.database_size_bytes, 0)
            self.assertEqual(before, after)

    def test_missing_and_symlink_paths_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertFalse(check_database(root / "missing.sqlite3").healthy)
            source = root / "source.sqlite3"
            with sqlite3.connect(source):
                pass
            link = root / "linked.sqlite3"
            link.symlink_to(source)
            self.assertFalse(check_database(link).healthy)

    def test_timeout_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "db.sqlite3"
            with sqlite3.connect(path):
                pass
            for timeout in (0, -1, 31, True):
                with self.subTest(timeout=timeout):
                    with self.assertRaises(ValueError):
                        check_database(path, timeout_seconds=timeout)

    def test_unreadable_database_returns_safe_error_code(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "not-sqlite.sqlite3"
            path.write_text("not a sqlite database", encoding="utf-8")
            report = check_database(path)
            self.assertFalse(report.healthy)
            self.assertEqual(report.error_code, "sqlite_error")


if __name__ == "__main__":
    unittest.main()
