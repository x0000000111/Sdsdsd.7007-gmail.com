"""Linux descriptor-anchored filesystem operations used by SQLite helpers.

The implementation deliberately fails closed outside Linux with /proc/self/fd,
O_NOFOLLOW, O_DIRECTORY, and dir_fd support. Parent components are opened one
at a time without following symlinks; SQLite is then given a proc-fd path to
the already-open file, not the caller-controlled pathname.

The directory permission check excludes group/other-writable non-sticky
parents. Sticky directories (for example /tmp) are supported. Processes running
as the same uid are within the trusted local security boundary.
"""

from __future__ import annotations

import os
import secrets
import stat
from pathlib import Path


class SafePathError(ValueError):
    """A path cannot be used with the required race-resistant semantics."""


def _require_linux_descriptor_support() -> None:
    if (
        not sys_platform_linux()
        or not hasattr(os, "O_NOFOLLOW")
        or not hasattr(os, "O_DIRECTORY")
        or not hasattr(os, "pread")
        or not os.path.isdir("/proc/self/fd")
        or os.open not in os.supports_dir_fd
        or os.link not in os.supports_dir_fd
        or os.unlink not in os.supports_dir_fd
    ):
        raise SafePathError("race_resistant_filesystem_operations_unavailable")


def sys_platform_linux() -> bool:
    # Keep the platform decision isolated for straightforward testing.
    import sys
    return sys.platform.startswith("linux")


def _absolute_parts(path: str | Path) -> tuple[Path, str]:
    if not isinstance(path, (str, Path)) or not str(path).strip():
        raise SafePathError("path_must_be_non_empty")
    candidate = Path(path).expanduser()
    if ".." in candidate.parts:
        raise SafePathError("parent_traversal_not_supported")
    absolute = Path(os.path.abspath(os.fspath(candidate)))
    if absolute == absolute.parent or not absolute.name:
        raise SafePathError("path_must_name_a_file")
    return absolute, absolute.name


def _open_parent_directory(path: str | Path) -> tuple[int, str]:
    _require_linux_descriptor_support()
    absolute, name = _absolute_parts(path)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
    current_fd = os.open("/", flags)
    try:
        for component in absolute.parts[1:-1]:
            next_fd = os.open(component, flags, dir_fd=current_fd)
            info = os.fstat(next_fd)
            if not stat.S_ISDIR(info.st_mode):
                os.close(next_fd)
                raise SafePathError("parent_component_not_directory")
            os.close(current_fd)
            current_fd = next_fd
        parent_info = os.fstat(current_fd)
        if parent_info.st_mode & 0o022 and not parent_info.st_mode & stat.S_ISVTX:
            raise SafePathError("parent_directory_shared_writable")
        return current_fd, name
    except Exception:
        os.close(current_fd)
        raise


def open_existing_file(path: str | Path) -> tuple[int, int, str]:
    """Return pinned parent fd, regular-file fd, and SQLite read-only URI."""
    parent_fd, name = _open_parent_directory(path)
    try:
        file_fd = os.open(
            name,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0),
            dir_fd=parent_fd,
        )
        if not stat.S_ISREG(os.fstat(file_fd).st_mode):
            os.close(file_fd)
            raise SafePathError("file_must_be_regular")
        return parent_fd, file_fd, f"file:/proc/self/fd/{file_fd}?mode=ro"
    except Exception:
        os.close(parent_fd)
        raise


def open_destination_directory(path: str | Path) -> tuple[int, str]:
    """Pin the destination parent and reject an existing final entry."""
    parent_fd, name = _open_parent_directory(path)
    try:
        try:
            os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            return parent_fd, name
        raise SafePathError("destination_already_exists")
    except Exception:
        os.close(parent_fd)
        raise


def create_temporary_file(parent_fd: int, destination_name: str) -> tuple[int, str, str]:
    for _ in range(10):
        name = f".{destination_name}.{secrets.token_hex(16)}.tmp"
        try:
            fd = os.open(
                name,
                os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
                0o600,
                dir_fd=parent_fd,
            )
            return fd, name, f"file:/proc/self/fd/{fd}"
        except FileExistsError:
            continue
    raise SafePathError("temporary_file_creation_failed")


def publish_open_file(parent_fd: int, file_fd: int, destination_name: str) -> None:
    """Atomically publish the already-open inode without replacing a target."""
    if not stat.S_ISREG(os.fstat(file_fd).st_mode):
        raise SafePathError("temporary_file_not_regular")
    os.link(
        f"/proc/self/fd/{file_fd}",
        destination_name,
        dst_dir_fd=parent_fd,
        follow_symlinks=True,
    )
    published = os.stat(destination_name, dir_fd=parent_fd, follow_symlinks=False)
    opened = os.fstat(file_fd)
    if (published.st_dev, published.st_ino) != (opened.st_dev, opened.st_ino):
        raise SafePathError("published_file_identity_mismatch")
    os.fsync(parent_fd)


def cleanup_temporary_file(parent_fd: int, file_fd: int, name: str) -> None:
    """Remove only the temp directory entry if it still names our open inode."""
    try:
        entry = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        opened = os.fstat(file_fd)
        if (entry.st_dev, entry.st_ino) == (opened.st_dev, opened.st_ino):
            os.unlink(name, dir_fd=parent_fd)
            os.fsync(parent_fd)
    except FileNotFoundError:
        pass
