import json
from pathlib import Path

from saada.security_review import scan, to_sarif


def test_detects_secret_and_dangerous_python_calls(tmp_path):
    (tmp_path / "sample.py").write_text(
        'import subprocess\n'
        'subprocess.run("echo hi", shell=True)\n'
        'eval("1 + 1")\n'
        'requests.get("https://example.invalid", verify=False)\n',
        encoding="utf-8",
    )
    (tmp_path / "settings.env").write_text(
        'API_KEY="abcdefghijklmnoPQRSTUVWXYZ123456"\n', encoding="utf-8"
    )
    report = scan(tmp_path)
    rules = {item.rule_id for item in report.findings}
    assert "SAADA.PY.SHELL_TRUE" in rules
    assert "SAADA.PY.EVAL" in rules
    assert "SAADA.PY.TLS_VERIFY_OFF" in rules
    assert "SAADA.SECRET.CONFIG" in rules
    assert report.counts["high"] >= 3
    assert report.risk_score > 0


def test_detects_ci_write_all_and_unpinned_action(tmp_path):
    (tmp_path / "pipeline.yml").write_text(
        "permissions: write-all\nsteps:\n  - uses: actions/checkout@v4\n",
        encoding="utf-8",
    )
    report = scan(tmp_path)
    rules = {item.rule_id for item in report.findings}
    assert "SAADA.CI.WRITE_ALL" in rules
    assert "SAADA.CI.UNPINNED_ACTION" in rules


def test_sarif_output_has_locations_and_rule_metadata(tmp_path):
    (tmp_path / "bad.py").write_text('eval("payload")\n', encoding="utf-8")
    report = scan(tmp_path)
    sarif = to_sarif(report)
    assert sarif["version"] == "2.1.0"
    result = sarif["runs"][0]["results"][0]
    assert result["ruleId"] == "SAADA.PY.EVAL"
    assert result["locations"][0]["physicalLocation"]["region"]["startLine"] == 1


def test_scanner_skips_symlinks_and_large_files(tmp_path):
    secret = tmp_path / "secret.env"
    secret.write_text('PASSWORD="abcdefghijklmnoPQRSTUVWXYZ123456"\n', encoding="utf-8")
    link = tmp_path / "linked.env"
    try:
        link.symlink_to(secret)
    except (OSError, NotImplementedError):
        pass
    huge = tmp_path / "huge.py"
    huge.write_bytes(b"x" * 1_000_001)
    report = scan(tmp_path)
    assert report.files_scanned == 1
    assert all(item.path == "secret.env" for item in report.findings)


def test_invalid_root_is_rejected(tmp_path):
    import pytest
    from saada.security_review import scan

    with pytest.raises(ValueError, match="review_root_must_be_directory"):
        scan(tmp_path / "missing")
