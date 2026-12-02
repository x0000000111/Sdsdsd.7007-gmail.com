"""Tests for verified local SQLite backup and restore."""

import hashlib
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from saada import backup
from saada.backup import BackupError, backup_database, restore_database


@unittest.skipUnless(os.name == "posix" and Path("/proc/self/fd").is_dir(), "Linux proc-fd support required")
class BackupRestoreTests(unittest.TestCase):
    def test_backup_and_restore_round_trip_in_wal_mode(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("CREATE TABLE records (value TEXT NOT NULL)")
                connection.execute("INSERT INTO records VALUES ('before')")
                connection.commit()
            backup_path = root / "snapshot.sqlite3"
            digest = backup_database(source, backup_path)
            self.assertEqual(digest, hashlib.sha256(backup_path.read_bytes()).hexdigest())
            with sqlite3.connect(source) as connection:
                connection.execute("INSERT INTO records VALUES ('after')")
                connection.commit()
            restored = root / "restored.sqlite3"
            restored_digest = restore_database(backup_path, restored, expected_sha256=digest)
            self.assertEqual(restored_digest, hashlib.sha256(restored.read_bytes()).hexdigest())
            with sqlite3.connect(restored) as connection:
                self.assertEqual(connection.execute("SELECT value FROM records ORDER BY rowid").fetchall(), [("before",)])

    def test_restore_rejects_digest_mismatch_without_creating_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("CREATE TABLE t (value INTEGER)")
            backup_path = root / "backup.sqlite3"
            backup_database(source, backup_path)
            destination = root / "restored.sqlite3"
            with self.assertRaises(BackupError):
                restore_database(backup_path, destination, expected_sha256="0" * 64)
            self.assertFalse(destination.exists())

    def test_restore_rejects_group_or_other_writable_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("CREATE TABLE t (value INTEGER)")
            backup_path = root / "backup.sqlite3"
            digest = backup_database(source, backup_path)
            backup_path.chmod(0o666)
            destination = root / "restored.sqlite3"
            with self.assertRaises(BackupError):
                restore_database(backup_path, destination, expected_sha256=digest)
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

    def test_symlink_source_and_symlinked_parent_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            real = root / "real"
            real.mkdir()
            source = real / "source.sqlite3"
            with sqlite3.connect(source):
                pass
            file_link = root / "file-link.sqlite3"
            file_link.symlink_to(source)
            dir_link = root / "dir-link"
            dir_link.symlink_to(real, target_is_directory=True)
            with self.assertRaises(BackupError):
                backup_database(file_link, root / "bad1.sqlite3")
            with self.assertRaises(BackupError):
                backup_database(dir_link / "source.sqlite3", root / "bad2.sqlite3")

    def test_open_source_descriptor_survives_parent_path_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = root / "original"
            original.mkdir()
            source = original / "db.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("CREATE TABLE t(value)")
                connection.execute("INSERT INTO t VALUES ('pinned')")
            moved = root / "moved"
            real_open = backup.open_existing_file
            def open_then_swap(path):
                result = real_open(path)
                os.rename(original, moved)
                original.mkdir()
                (original / "db.sqlite3").write_text("not sqlite", encoding="utf-8")
                return result
            with patch.object(backup, "open_existing_file", open_then_swap):
                digest = backup_database(source, root / "snapshot.sqlite3")
            self.assertTrue(digest)
            with sqlite3.connect(root / "snapshot.sqlite3") as connection:
                self.assertEqual(connection.execute("SELECT value FROM t").fetchall(), [("pinned",)])

    def test_destination_parent_replacement_does_not_redirect_publication(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = root / "original"
            original.mkdir()
            source = root / "source.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("CREATE TABLE t(value)")
                connection.execute("INSERT INTO t VALUES ('safe')")
            moved = root / "moved"
            real_open = backup.open_destination_directory
            def open_then_swap(target):
                result = real_open(target)
                os.rename(original, moved)
                original.mkdir()
                return result
            destination = original / "snapshot.sqlite3"
            with patch.object(backup, "open_destination_directory", open_then_swap):
                backup_database(source, destination)
            self.assertTrue((moved / "snapshot.sqlite3").is_file())
            self.assertFalse(destination.exists())
            with sqlite3.connect(moved / "snapshot.sqlite3") as connection:
                self.assertEqual(connection.execute("SELECT value FROM t").fetchall(), [("safe",)])


if __name__ == "__main__":
    unittest.main()
