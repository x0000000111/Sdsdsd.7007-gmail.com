"""Tests for verified local SQLite backup and restore."""

import hashlib
import sqlite3
import tempfile
import unittest
from pathlib import Path

from saada.backup import BackupError, backup_database, restore_database


class BackupRestoreTests(unittest.TestCase):
    def test_backup_and_restore_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("CREATE TABLE records (value TEXT NOT NULL)")
                connection.execute("INSERT INTO records VALUES ('before')")
                connection.commit()

            backup = root / "snapshot.sqlite3"
            digest = backup_database(source, backup)
            self.assertEqual(digest, hashlib.sha256(backup.read_bytes()).hexdigest())

            with sqlite3.connect(source) as connection:
                connection.execute("INSERT INTO records VALUES ('after')")
                connection.commit()

            restored = root / "restored.sqlite3"
            restored_digest = restore_database(
                backup, restored, expected_sha256=digest
            )
            self.assertEqual(restored_digest, hashlib.sha256(restored.read_bytes()).hexdigest())
            with sqlite3.connect(restored) as connection:
                values = connection.execute(
                    "SELECT value FROM records ORDER BY rowid"
                ).fetchall()
            self.assertEqual(values, [("before",)])

    def test_restore_rejects_digest_mismatch_without_creating_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("CREATE TABLE t (value INTEGER)")
            backup = root / "backup.sqlite3"
            backup_database(source, backup)
            destination = root / "restored.sqlite3"
            with self.assertRaises(BackupError):
                restore_database(backup, destination, expected_sha256="0" * 64)
            self.assertFalse(destination.exists())

    def test_destinations_are_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("CREATE TABLE t (value INTEGER)")
            destination = root / "backup.sqlite3"
            destination.write_text("preserve", encoding="utf-8")
            with self.assertRaises(BackupError):
                backup_database(source, destination)
            self.assertEqual(destination.read_text(encoding="utf-8"), "preserve")

    def test_symlink_source_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("CREATE TABLE t (value INTEGER)")
            link = root / "link.sqlite3"
            link.symlink_to(source)
            with self.assertRaises(BackupError):
                backup_database(link, root / "backup.sqlite3")


if __name__ == "__main__":
    unittest.main()
