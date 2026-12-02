import os
import stat

import pytest

from saada.runtime import _private_database_path, _private_directory, build_application


def test_runtime_requires_project_and_key():
    with pytest.raises(RuntimeError, match="GOOGLE_CLOUD_PROJECT_required"):
        build_application(environ={})


def test_runtime_requires_strong_hmac_key():
    with pytest.raises(RuntimeError, match="SAADA_AUDIT_HMAC_KEY"):
        build_application(environ={
            "GOOGLE_CLOUD_PROJECT": "test-project",
            "SAADA_DATA_DIR": "/tmp/not-used",
            "SAADA_AUDIT_HMAC_KEY": "short",
        })


def test_private_directory_rejects_permissive_mode(tmp_path):
    directory = tmp_path / "data"
    directory.mkdir(mode=0o700)
    directory.chmod(0o755)
    with pytest.raises(RuntimeError, match="permissions_must_be_0700"):
        _private_directory(str(directory))


def test_private_database_path_rejects_symlink(tmp_path):
    target = tmp_path / "target.sqlite3"
    target.write_text("")
    link = tmp_path / "tasks.sqlite3"
    link.symlink_to(target)
    with pytest.raises(RuntimeError, match="must_not_be_a_symlink"):
        _private_database_path(tmp_path, "tasks.sqlite3")


def test_private_database_path_rejects_permissive_file(tmp_path):
    path = tmp_path / "tasks.sqlite3"
    path.write_text("")
    path.chmod(0o644)
    with pytest.raises(RuntimeError, match="permissions_must_be_0600"):
        _private_database_path(tmp_path, "tasks.sqlite3")
