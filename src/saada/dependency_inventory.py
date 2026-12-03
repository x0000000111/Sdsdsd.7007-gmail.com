"""Offline audit for caller-supplied requirements-style dependency text.

Only exact PEP 508-style name==version pins are accepted by this narrow parser.
This is an inventory/pinning check, not a vulnerability or license scanner.
"""
from __future__ import annotations

import re
from typing import Any

_REQUIREMENT = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\\[[A-Za-z0-9_,.-]+\\])?=="
    r"([A-Za-z0-9][A-Za-z0-9.!+_-]*)"
    r"(?:\\s*;\\s*.+)?$"
)
_NAME_NORMALIZE = re.compile(r"[-_.]+")


def _canonical_name(name: str) -> str:
    return _NAME_NORMALIZE.sub("-", name).lower()


def audit_requirements_text(content: Any) -> dict[str, Any]:
    """Inspect supplied requirements text without reading files or using network."""
    if not isinstance(content, str):
        return {
            "valid_input": False,
            "findings": [{"code": "MALFORMED_CONTENT", "line": 0,
                          "message": "Requirements content must be text."}],
            "packages": [],
            "network_access": False,
        }

    findings: list[dict[str, Any]] = []
    packages: list[dict[str, str]] = []
    seen: set[str] = set()
    for line_number, raw in enumerate(content.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith(("-", "--")) or "://" in line or line.startswith(("git+", "hg+", "svn+")):
            findings.append({"code": "UNSUPPORTED_OR_REMOTE_REQUIREMENT", "line": line_number,
                             "message": "Options, includes, editable installs, VCS and URL requirements are rejected."})
            continue
        requirement = line.split(" #", 1)[0].strip()
        match = _REQUIREMENT.fullmatch(requirement)
        if not match:
            findings.append({"code": "UNPINNED_OR_UNSUPPORTED_REQUIREMENT", "line": line_number,
                             "message": "Requirement must use an exact name==version pin; unsupported syntax is rejected."})
            continue
        name, version = match.groups()
        canonical = _canonical_name(name)
        if canonical in seen:
            findings.append({"code": "DUPLICATE_PACKAGE", "line": line_number,
                             "message": f"Duplicate normalized package name: {canonical}."})
            continue
        seen.add(canonical)
        packages.append({"name": canonical, "version": version})
    return {
        "valid_input": True,
        "clean": not findings,
        "findings": findings,
        "packages": packages,
        "package_count": len(packages),
        "network_access": False,
        "security_scan_performed": False,
    }
