"""Tests for read-only SQLite health diagnostics."""

import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from saada import health
from saada.health import check_database


@unittest.skipUnless(os.name == "posix" and Path("/proc/self/fd").is_dir(), "Linux proc-fd support required")
class DatabaseHealthTests(unittest.TestCase):
    def test_reports_healthy_wal_database_without_modifying_it(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "saada.sqlite3"
            with sqlite3.connect(path) as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("PRAGMA user_version=7")
                connection.execute("CREATE TABLE sample (value TEXT)")
                connection.execute("INSERT INTO sample VALUES ('stable')")
            report = check_database(path)
            self.assertTrue(report.healthy)
            self.assertEqual(report.integrity_check, "ok")
            self.assertEqual(report.schema_version, 7)
            self.assertGreater(report.database_size_bytes, 0)

    def test_missing_symlink_file_and_symlinked_parent_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertFalse(check_database(root / "missing.sqlite3").healthy)
            real = root / "real"
            real.mkdir()
            source = real / "source.sqlite3"
            with sqlite3.connect(source):
                pass
            file_link = root / "linked.sqlite3"
            file_link.symlink_to(source)
            dir_link = root / "dir-link"
            dir_link.symlink_to(real, target_is_directory=True)
            self.assertFalse(check_database(file_link).healthy)
            self.assertFalse(check_database(dir_link / "source.sqlite3").healthy)

    def test_timeout_is_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "db.sqlite3"
            with sqlite3.connect(path):
                pass
            for timeout in (0, -1, 31, True):
                with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                    check_database(path, timeout_seconds=timeout)

    def test_parent_path_replacement_does_not_redirect_open_database(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = root / "original"
            original.mkdir()
            path = original / "db.sqlite3"
            with sqlite3.connect(path) as connection:
                connection.execute("CREATE TABLE t(value)")
                connection.execute("INSERT INTO t VALUES ('pinned')")
            moved = root / "moved"
            real_open = health.open_existing_file
            def open_then_swap(target):
                result = real_open(target)
                os.rename(original, moved)
                original.mkdir()
                (original / "db.sqlite3").write_text("not sqlite", encoding="utf-8")
                return result
            with patch.object(health, "open_existing_file", open_then_swap):
                report = check_database(path)
            self.assertTrue(report.healthy)


if __name__ == "__main__":
    unittest.main()
