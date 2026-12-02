"""Fail-closed production WSGI application factory.

This module configures local durable SQLite stores and Firebase ID-token
verification. It does not provision cloud resources or configure IAM.
"""
from __future__ import annotations

import os
import stat
from pathlib import Path

from .api import SaadaApplication
from .audit import AuditLog
from .firebase_identity import FirebaseIdentityVerifier
from .storage import TaskRepository


def _private_directory(raw_path: str) -> Path:
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise RuntimeError("SAADA_DATA_DIR_required")
    path = Path(raw_path).expanduser()
    if not path.is_absolute():
        raise RuntimeError("SAADA_DATA_DIR_must_be_absolute")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink() or path.resolve() != path or not path.is_dir():
        raise RuntimeError("SAADA_DATA_DIR_must_be_a_real_directory")
    mode = stat.S_IMODE(path.stat().st_mode)
    if mode & 0o077:
        raise RuntimeError("SAADA_DATA_DIR_permissions_must_be_0700")
    return path.resolve()


def _private_database_path(directory: Path, filename: str) -> str:
    path = directory / filename
    if path.is_symlink():
        raise RuntimeError("database_path_must_not_be_a_symlink")
    if path.exists():
        if not path.is_file() or stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise RuntimeError("database_file_permissions_must_be_0600")
    return str(path)


def build_application(*, environ=None):
    """Build the supervised WSGI app; missing production controls fail startup."""
    env = os.environ if environ is None else environ
    project_id = env.get("GOOGLE_CLOUD_PROJECT", "").strip()
    data_dir_value = env.get("SAADA_DATA_DIR", "").strip()
    hmac_key = env.get("SAADA_AUDIT_HMAC_KEY", "")
    if not project_id:
        raise RuntimeError("GOOGLE_CLOUD_PROJECT_required")
    if not hmac_key or len(hmac_key.encode("utf-8")) < 32:
        raise RuntimeError("SAADA_AUDIT_HMAC_KEY_minimum_32_bytes_required")

    old_umask = os.umask(0o077)
    try:
        data_dir = _private_directory(data_dir_value)
        task_path = _private_database_path(data_dir, "tasks.sqlite3")
        audit_path = _private_database_path(data_dir, "audit.sqlite3")
        repository = TaskRepository(task_path)
        audit_log = AuditLog(audit_path, integrity_key=hmac_key)
        if not audit_log.integrity_protected or not audit_log.verify():
            raise RuntimeError("audit_integrity_initialization_failed")
        verifier = FirebaseIdentityVerifier(project_id)
        return SaadaApplication(
            repository=repository,
            identity_verifier=verifier,
            identity_project_id=project_id,
            audit_log=audit_log,
        )
    except Exception:
        # Fail closed. Do not leave partially opened stores around on startup.
        for name in ("repository", "audit_log"):
            resource = locals().get(name)
            if resource is not None:
                try:
                    resource.close()
                except Exception:
                    pass
        raise
    finally:
        os.umask(old_umask)
