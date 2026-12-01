"""Read-only SQLite health diagnostics for SAADA.

The checker opens an existing database in read-only mode and never repairs,
migrates, checkpoints, or changes database settings.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote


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
    """Return a bounded, read-only health snapshot for an existing SQLite file."""
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ValueError("timeout_seconds must be a positive number")
    if timeout_seconds <= 0 or timeout_seconds > 30:
        raise ValueError("timeout_seconds must be greater than 0 and at most 30")
    if not isinstance(path, (str, Path)) or not str(path).strip():
        raise ValueError("database path must be a non-empty path")

    candidate = Path(path).expanduser()
    if candidate.is_symlink() or not candidate.is_file():
        return DatabaseHealth(False, "not_checked", "unknown", -1, "", 0, "database_unavailable")

    database = candidate.resolve(strict=True)
    size = database.stat().st_size
    uri = f"file:{quote(str(database))}?mode=ro"
    try:
        connection = sqlite3.connect(
            uri, uri=True, timeout=float(timeout_seconds)
        )
        try:
            integrity_rows = connection.execute("PRAGMA quick_check").fetchall()
            integrity = "ok" if integrity_rows == [("ok",)] else "failed"
            journal_mode = str(connection.execute("PRAGMA journal_mode").fetchone()[0])
            schema_version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            sqlite_version = sqlite3.sqlite_version
        finally:
            connection.close()
    except sqlite3.Error:
        return DatabaseHealth(
            False, "not_checked", "unknown", -1, sqlite3.sqlite_version,
            size, "sqlite_error",
        )

    return DatabaseHealth(
        integrity == "ok",
        integrity,
        journal_mode,
        schema_version,
        sqlite_version,
        size,
        "" if integrity == "ok" else "integrity_check_failed",
    )
