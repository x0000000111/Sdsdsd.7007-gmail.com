import io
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



def test_runtime_factory_builds_private_durable_app(tmp_path, monkeypatch):
    import saada.runtime as runtime

    class StubVerifier:
        def __init__(self, project_id):
            self.project_id = project_id

    monkeypatch.setattr(runtime, "FirebaseIdentityVerifier", StubVerifier)
    data_dir = tmp_path / "private-data"
    app = runtime.build_application(environ={
        "GOOGLE_CLOUD_PROJECT": "test-project",
        "SAADA_DATA_DIR": str(data_dir),
        "SAADA_AUDIT_HMAC_KEY": "h" * 32,
    })
    try:
        assert app._identity_project_id == "test-project"
        assert app._audit_log.integrity_protected
        assert app._audit_log.verify()
        for filename in ("tasks.sqlite3", "audit.sqlite3"):
            assert stat.S_IMODE((data_dir / filename).stat().st_mode) == 0o600
        response = {}

        def start_response(status, headers):
            response["status"] = status
            response["headers"] = dict(headers)

        body = b"".join(app(
            {"REQUEST_METHOD": "GET", "PATH_INFO": "/health"},
            start_response,
        ))
        assert response["status"] == "200 OK"
        assert b'"status":"ok"' in body
    finally:
        app.repository.close()
        app._audit_log.close()
