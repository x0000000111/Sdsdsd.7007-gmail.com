"""Verified local SQLite backup and restore using pinned file descriptors.

The helpers require Linux /proc/self/fd and descriptor-relative no-follow
filesystem operations. Unsupported platforms fail closed. Backups use SQLite's
online backup API, so WAL databases are handled by SQLite rather than copied as
raw files. Destinations are created exclusively and atomically.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import re
import sqlite3
import stat
from pathlib import Path

from ._safe_fs import (
    SafePathError,
    cleanup_temporary_file,
    create_temporary_file,
    open_destination_directory,
    open_existing_file,
    publish_open_file,
)


class BackupError(ValueError):
    """Raised when a backup or restore cannot be completed safely."""


def _translate_path_error(exc: Exception) -> BackupError:
    return BackupError("safe_filesystem_operation_failed")


def _sha256_fd(fd: int) -> str:
    digest = hashlib.sha256()
    offset = 0
    while True:
        chunk = os.pread(fd, 1024 * 1024, offset)
        if not chunk:
            break
        digest.update(chunk)
        offset += len(chunk)
    return digest.hexdigest()


def _integrity_check(connection: sqlite3.Connection) -> None:
    rows = connection.execute("PRAGMA integrity_check").fetchall()
    if rows != [("ok",)]:
        raise BackupError("SQLite integrity check failed")


def _atomic_database(destination_path: str | Path, populate) -> str:
    parent_fd = temp_fd = None
    temp_name = ""
    try:
        parent_fd, destination_name = open_destination_directory(destination_path)
        temp_fd, temp_name, temp_uri = create_temporary_file(parent_fd, destination_name)
        target = sqlite3.connect(temp_uri, uri=True)
        try:
            populate(target)
            _integrity_check(target)
        finally:
            target.close()
        os.fsync(temp_fd)
        digest = _sha256_fd(temp_fd)
        publish_open_file(parent_fd, temp_fd, destination_name)
        return digest
    except (SafePathError, OSError, sqlite3.Error) as exc:
        raise _translate_path_error(exc) from exc
    finally:
        if parent_fd is not None and temp_fd is not None:
            cleanup_temporary_file(parent_fd, temp_fd, temp_name)
        if temp_fd is not None:
            os.close(temp_fd)
        if parent_fd is not None:
            os.close(parent_fd)


def backup_database(source_path: str | Path, destination_path: str | Path) -> str:
    """Create a consistent SQLite backup and return its SHA-256 digest."""
    parent_fd = source_fd = None
    try:
        parent_fd, source_fd, source_uri = open_existing_file(source_path)

        def populate(target: sqlite3.Connection) -> None:
            source = sqlite3.connect(source_uri, uri=True)
            try:
                source.backup(target)
            finally:
                source.close()

        return _atomic_database(destination_path, populate)
    except (SafePathError, OSError, sqlite3.Error) as exc:
        raise _translate_path_error(exc) from exc
    finally:
        if source_fd is not None:
            os.close(source_fd)
        if parent_fd is not None:
            os.close(parent_fd)


def restore_database(
    backup_path: str | Path,
    destination_path: str | Path,
    *,
    expected_sha256: str,
) -> str:
    """Restore a verified backup to a new database path and return its digest."""
    if not isinstance(expected_sha256, str) or not re.fullmatch(
        r"[0-9a-fA-F]{64}", expected_sha256
    ):
        raise BackupError("expected_sha256 must be a 64-character hexadecimal digest")
    parent_fd = backup_fd = None
    try:
        parent_fd, backup_fd, backup_uri = open_existing_file(backup_path)
        backup_mode = os.fstat(backup_fd).st_mode
        if backup_mode & (stat.S_IWGRP | stat.S_IWOTH):
            raise BackupError("backup_file_must_not_be_group_or_other_writable")
        actual = _sha256_fd(backup_fd)
        if not hmac.compare_digest(actual, expected_sha256.lower()):
            raise BackupError("backup SHA-256 does not match the expected digest")

        def populate(target: sqlite3.Connection) -> None:
            source = sqlite3.connect(backup_uri, uri=True)
            try:
                _integrity_check(source)
                source.backup(target)
            finally:
                source.close()

        return _atomic_database(destination_path, populate)
    except BackupError:
        raise
    except (SafePathError, OSError, sqlite3.Error) as exc:
        raise _translate_path_error(exc) from exc
    finally:
        if backup_fd is not None:
            os.close(backup_fd)
        if parent_fd is not None:
            os.close(parent_fd)
