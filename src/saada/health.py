"""Read-only SQLite health diagnostics using a pinned database descriptor.

Linux descriptor-relative no-follow operations and /proc/self/fd are required;
unsupported platforms fail closed rather than falling back to racy path checks.
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from ._safe_fs import SafePathError, open_existing_file


@dataclass(frozen=True)
class DatabaseHealth:
    healthy: bool
    integrity_check: str
    journal_mode: str
    schema_version: int
    sqlite_version: str
    database_size_bytes: int
    error_code: str = ""


def check_database(path: str | Path, *, timeout_seconds: float = 2.0) -> DatabaseHealth:
    """Return a bounded, read-only health snapshot for a pinned SQLite file."""
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ValueError("timeout_seconds must be a positive number")
    if timeout_seconds <= 0 or timeout_seconds > 30:
        raise ValueError("timeout_seconds must be greater than 0 and at most 30")
    if not isinstance(path, (str, Path)) or not str(path).strip():
        raise ValueError("database path must be a non-empty path")

    parent_fd = database_fd = None
    try:
        parent_fd, database_fd, uri = open_existing_file(path)
        size = os.fstat(database_fd).st_size
        connection = sqlite3.connect(uri, uri=True, timeout=float(timeout_seconds))
        try:
            integrity_rows = connection.execute("PRAGMA quick_check").fetchall()
            integrity = "ok" if integrity_rows == [("ok",)] else "failed"
            journal_mode = str(connection.execute("PRAGMA journal_mode").fetchone()[0])
            schema_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            sqlite_version = sqlite3.sqlite_version
        finally:
            connection.close()
        return DatabaseHealth(
            integrity == "ok", integrity, journal_mode, schema_version,
            sqlite_version, size,
            "" if integrity == "ok" else "integrity_check_failed",
        )
    except (SafePathError, OSError, sqlite3.Error):
        return DatabaseHealth(
            False, "not_checked", "unknown", -1, sqlite3.sqlite_version,
            0, "database_unavailable",
        )
    finally:
        if database_fd is not None:
            os.close(database_fd)
        if parent_fd is not None:
            os.close(parent_fd)
