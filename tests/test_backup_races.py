"""Adversarial and failure-injection tests for SQLite backup path handling."""

import os
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from saada import backup
from saada.backup import BackupError, backup_database


@unittest.skipUnless(Path("/proc/self/fd").is_dir(), "Linux proc-fd support required")
class BackupRaceTests(unittest.TestCase):
    def test_backup_remains_consistent_during_concurrent_wal_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "concurrent.sqlite3"
            with sqlite3.connect(source) as connection:
                connection.execute("PRAGMA journal_mode=WAL")
                connection.execute("CREATE TABLE records (value INTEGER NOT NULL)")
                connection.execute("INSERT INTO records VALUES (0)")
            started = threading.Event()
            stop = threading.Event()

            def writer():
                connection = sqlite3.connect(source, timeout=5)
                try:
                    started.set()
                    value = 1
                    while not stop.is_set() and value <= 300:
                        connection.execute("INSERT INTO records VALUES (?)", (value,))
                        connection.commit()
                        value += 1
                finally:
                    connection.close()

            thread = threading.Thread(target=writer)
            thread.start()
            self.assertTrue(started.wait(2))
            try:
                destination = root / "concurrent-backup.sqlite3"
                backup_database(source, destination)
            finally:
                stop.set()
                thread.join(5)
            self.assertFalse(thread.is_alive())
            with sqlite3.connect(destination) as connection:
                self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone(), ("ok",))
                count = connection.execute("SELECT count(*) FROM records").fetchone()[0]
                self.assertGreaterEqual(count, 1)
                self.assertLessEqual(count, 301)

    def test_backup_includes_committed_wal_sentinel(self):
        """A pinned proc-fd SQLite source must include committed WAL pages."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "wal-sentinel.sqlite3"
            destination = root / "wal-sentinel-backup.sqlite3"
            writer = sqlite3.connect(source)
            try:
                writer.execute("PRAGMA journal_mode=WAL")
                writer.execute("PRAGMA wal_autocheckpoint=0")
                writer.execute(
                    "CREATE TABLE records (marker TEXT PRIMARY KEY NOT NULL)"
                )
                writer.commit()
                sentinel = "committed-before-backup-7f3c9a"
                writer.execute("INSERT INTO records VALUES (?)", (sentinel,))
                writer.commit()

                wal_path = Path(str(source) + "-wal")
                self.assertTrue(wal_path.exists(), "test requires an active WAL file")
                self.assertGreater(wal_path.stat().st_size, 0)

                backup_database(source, destination)

                with sqlite3.connect(destination) as restored:
                    self.assertEqual(
                        restored.execute(
                            "SELECT marker FROM records WHERE marker = ?", (sentinel,)
                        ).fetchone(),
                        (sentinel,),
                        "backup omitted a committed record stored in the WAL",
                    )
            finally:
                writer.close()

    def test_unsafe_shared_writable_destination_parent_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            with sqlite3.connect(source):
                pass
            shared = root / "shared"
            shared.mkdir()
            shared.chmod(0o777)
            with self.assertRaises(BackupError):
                backup_database(source, shared / "backup.sqlite3")

    def test_non_regular_source_is_rejected_without_blocking(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fifo = root / "source.fifo"
            os.mkfifo(fifo)
            with self.assertRaises(BackupError):
                backup_database(fifo, root / "backup.sqlite3")

    def test_interrupted_publication_cleans_up_temporary_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.sqlite3"
            with sqlite3.connect(source):
                pass
            destination = root / "backup.sqlite3"
            with patch.object(backup, "publish_open_file", side_effect=OSError("simulated interruption")):
                with self.assertRaises(BackupError):
                    backup_database(source, destination)
            self.assertFalse(destination.exists())
            self.assertEqual(list(root.glob(".backup.sqlite3.*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
