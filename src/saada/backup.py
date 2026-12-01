"""Verified, local SQLite backup and restore helpers.

Backups use SQLite's online backup API (not a filesystem copy of a live WAL
database). Destinations are created exclusively and atomically. Restore always
targets a new path; callers must explicitly supply the expected SHA-256 digest.
This module does not schedule jobs, encrypt files, or upload data.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import sqlite3
import tempfile
from pathlib import Path
from urllib.parse import quote


class BackupError(ValueError):
    """Raised when a backup or restore cannot be completed safely."""


def _existing_database(path: str | Path, label: str) -> Path:
    if not isinstance(path, (str, Path)) or not str(path).strip():
        raise BackupError(f"{label} path must be a non-empty path")
    candidate = Path(path).expanduser()
    if candidate.is_symlink() or not candidate.is_file():
        raise BackupError(f"{label} must be an existing regular, non-symlink file")
    return candidate.resolve(strict=True)


def _new_destination(path: str | Path) -> Path:
    if not isinstance(path, (str, Path)) or not str(path).strip():
        raise BackupError("destination path must be a non-empty path")
    destination = Path(path).expanduser()
    if destination.exists() or destination.is_symlink():
        raise BackupError("destination already exists")
    parent = destination.parent.resolve(strict=True)
    if not parent.is_dir():
        raise BackupError("destination parent must be an existing directory")
    return parent / destination.name


def _integrity_check(connection: sqlite3.Connection) -> None:
    rows = connection.execute("PRAGMA integrity_check").fetchall()
    if rows != [("ok",)]:
        raise BackupError("SQLite integrity check failed")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_database(destination: Path, populate) -> str:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        target = sqlite3.connect(temporary)
        try:
            populate(target)
            _integrity_check(target)
        finally:
            target.close()
        with temporary.open("rb") as stream:
            os.fsync(stream.fileno())
        digest = _sha256(temporary)
        # A hard link provides exclusive creation: it never replaces an
        # existing destination, even if another process races this operation.
        os.link(temporary, destination)
        return digest
    except FileExistsError as exc:
        raise BackupError("destination already exists") from exc
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def backup_database(source_path: str | Path, destination_path: str | Path) -> str:
    """Create a consistent SQLite backup and return its SHA-256 digest."""
    source = _existing_database(source_path, "source")
    destination = _new_destination(destination_path)

    def populate(target: sqlite3.Connection) -> None:
        uri = f"file:{quote(str(source))}?mode=ro"
        live = sqlite3.connect(uri, uri=True)
        try:
            live.backup(target)
        finally:
            live.close()

    return _atomic_database(destination, populate)


def restore_database(
    backup_path: str | Path,
    destination_path: str | Path,
    *,
    expected_sha256: str,
) -> str:
    """Restore a verified backup to a new database path and return its digest."""
    backup = _existing_database(backup_path, "backup")
    destination = _new_destination(destination_path)
    if not isinstance(expected_sha256, str) or not re.fullmatch(
        r"[0-9a-fA-F]{64}", expected_sha256
    ):
        raise BackupError("expected_sha256 must be a 64-character hexadecimal digest")
    actual = _sha256(backup)
    if not hmac.compare_digest(actual, expected_sha256.lower()):
        raise BackupError("backup SHA-256 does not match the expected digest")

    def populate(target: sqlite3.Connection) -> None:
        uri = f"file:{quote(str(backup))}?mode=ro"
        source = sqlite3.connect(uri, uri=True)
        try:
            _integrity_check(source)
            source.backup(target)
        finally:
            source.close()

    return _atomic_database(destination, populate)
