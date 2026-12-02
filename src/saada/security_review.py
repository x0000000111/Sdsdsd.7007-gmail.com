"""Deterministic, read-only security review for a local SAADA source tree.

The scanner never imports or executes scanned code and never modifies the target tree.
It is a lightweight guardrail, not a substitute for SAST, dependency analysis or human review.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

RULE_VERSION = "1.0"
MAX_FILE_BYTES = 1_000_000
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", ".tox", "dist", "build"}
TEXT_SUFFIXES = {".py", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".json", ".sh", ".env", ".md", ".txt"}
SECRET_PATTERNS = (
    ("SAADA.SECRET.PRIVATE_KEY", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("SAADA.SECRET.CLOUD_KEY", re.compile(r"(?i)\bAIza[0-9A-Za-z_-]{30,}\b")),
    ("SAADA.SECRET.TOKEN_ASSIGNMENT", re.compile(r"(?i)\b(?:api[_-]?key|access[_-]?token|client[_-]?secret)\s*[:=]\s*['\"][A-Za-z0-9_./+=-]{16,}['\"]")),
)
DANGEROUS_CALLS = {
    "eval": ("SAADA.PY.EVAL", "Use a safe parser or explicit dispatch instead of eval()."),
    "exec": ("SAADA.PY.EXEC", "Dynamic code execution needs a narrowly justified design."),
    "pickle.loads": ("SAADA.PY.PICKLE", "Never deserialize untrusted pickle data."),
    "yaml.load": ("SAADA.PY.YAML_UNSAFE", "Use yaml.safe_load() for untrusted YAML."),
}
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    path: str
    line: int
    message: str
    recommendation: str


@dataclass(frozen=True)
class ReviewReport:
    root: str
    rule_version: str
    files_scanned: int
    findings: tuple[Finding, ...]

    @property
    def counts(self) -> dict[str, int]:
        return {level: sum(f.severity == level for f in self.findings)
                for level in ("critical", "high", "medium", "low", "info")}

    @property
    def risk_score(self) -> int:
        weights = {"critical": 10, "high": 7, "medium": 4, "low": 1, "info": 0}
        return min(100, sum(weights[f.severity] for f in self.findings))


def _line_number(text: str, match: re.Match[str]) -> int:
    return text.count("\n", 0, match.start()) + 1


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _call_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def _python_findings(path: str, text: str) -> list[Finding]:
    found: list[Finding] = []
    try:
        tree = ast.parse(text, filename=path)
    except SyntaxError as exc:
        return [Finding("SAADA.PY.PARSE", "medium", path, exc.lineno or 1,
                        "Python file could not be parsed; static checks may be incomplete.",
                        "Fix the syntax error and rerun the review.")]
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node.func)
        if name in DANGEROUS_CALLS:
            rule, recommendation = DANGEROUS_CALLS[name]
            found.append(Finding(rule, "high", path, node.lineno,
                                 f"Potentially unsafe call: {name}().", recommendation))
        if name.endswith("subprocess.run") or name.endswith("Popen") or name.endswith("subprocess.call"):
            if any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True
                   for k in node.keywords):
                found.append(Finding("SAADA.PY.SHELL_TRUE", "high", path, node.lineno,
                                     "Subprocess call enables shell=True.",
                                     "Pass an argument list with shell=False; validate all inputs."))
        if name.endswith("requests.get") or name.endswith("requests.post") or name.endswith("httpx.get"):
            if any(k.arg == "verify" and isinstance(k.value, ast.Constant) and k.value.value is False
                   for k in node.keywords):
                found.append(Finding("SAADA.PY.TLS_VERIFY_OFF", "high", path, node.lineno,
                                     "HTTP client disables TLS certificate verification.",
                                     "Keep certificate verification enabled and configure trusted CAs properly."))
    return found


def _text_findings(path: str, text: str) -> list[Finding]:
    found: list[Finding] = []
    for rule, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(text):
            found.append(Finding(rule, "critical", path, _line_number(text, match),
                                 "Possible embedded credential or private key.",
                                 "Revoke exposed credentials, move secrets to a secret manager, and scan history."))
    if path.endswith((".yml", ".yaml")):
        for match in re.finditer(r"(?m)^\s*permissions\s*:\s*write-all\s*$", text):
            found.append(Finding("SAADA.CI.WRITE_ALL", "high", path, _line_number(text, match),
                                 "Workflow grants write-all permissions.",
                                 "Declare only the minimum required permissions per job."))
        for match in re.finditer(r"(?m)^\s*-\s*uses:\s*[^\s@]+@(?![0-9a-fA-F]{40}\b)[^\s]+", text):
            found.append(Finding("SAADA.CI.UNPINNED_ACTION", "medium", path, _line_number(text, match),
                                 "GitHub Action is not pinned to a full commit SHA.",
                                 "Pin third-party actions to a verified 40-character commit SHA."))
    if path.endswith((".env", ".ini", ".cfg")):
        for match in re.finditer(r"(?im)^\s*(?:SECRET|PASSWORD|TOKEN|API_KEY)\w*\s*=\s*\S+", text):
            value = match.group(0).split("=", 1)[-1].strip().strip("'\"")
            if value and value.lower() not in {"changeme", "example", "your_value_here"} and not value.startswith("$"):
                found.append(Finding("SAADA.SECRET.CONFIG", "high", path, _line_number(text, match),
                                     "Possible secret stored directly in a configuration file.",
                                     "Use environment injection or a managed secret store; do not commit secret values."))
    return found


def scan(root: str | os.PathLike[str]) -> ReviewReport:
    """Scan regular text files under root without following symlinks or executing code."""
    candidate = Path(root).expanduser()
    try:
        base = candidate.resolve(strict=True)
    except FileNotFoundError as exc:
        raise ValueError("review_root_must_be_directory") from exc
    if not base.is_dir():
        raise ValueError("review_root_must_be_directory")
    findings: list[Finding] = []
    files_scanned = 0
    for current, dirs, files in os.walk(base, topdown=True, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (Path(current) / d).is_symlink())
        for filename in sorted(files):
            file_path = Path(current) / filename
            if file_path.is_symlink() or file_path.suffix.lower() not in TEXT_SUFFIXES:
                continue
            try:
                if file_path.stat().st_size > MAX_FILE_BYTES:
                    continue
                text = file_path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            rel = file_path.relative_to(base).as_posix()
            files_scanned += 1
            findings.extend(_text_findings(rel, text))
            if file_path.suffix.lower() == ".py":
                findings.extend(_python_findings(rel, text))
    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f.severity, 99), f.path, f.line, f.rule_id))
    return ReviewReport(str(base), RULE_VERSION, files_scanned, tuple(findings))


def to_sarif(report: ReviewReport) -> dict:
    rules = {}
    results = []
    for finding in report.findings:
        rules[finding.rule_id] = {"id": finding.rule_id, "shortDescription": {"text": finding.rule_id}}
        results.append({
            "ruleId": finding.rule_id,
            "level": {"critical": "error", "high": "error", "medium": "warning",
                      "low": "note", "info": "note"}[finding.severity],
            "message": {"text": f"{finding.message} {finding.recommendation}"},
            "locations": [{"physicalLocation": {"artifactLocation": {"uri": finding.path},
                                                "region": {"startLine": finding.line}}}],
        })
    return {"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "runs": [{"tool": {"driver": {"name": "SAADA Security Review",
                                           "version": RULE_VERSION, "rules": list(rules.values())}},
                      "results": results}]}


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only SAADA source security review")
    parser.add_argument("root", nargs="?", default=".", help="directory to scan")
    parser.add_argument("--format", choices=("text", "json", "sarif"), default="text")
    args = parser.parse_args(argv)
    try:
        report = scan(args.root)
    except (OSError, ValueError) as exc:
        print(f"review failed: {exc}", file=sys.stderr)
        return 2
    payload = {"root": report.root, "rule_version": report.rule_version,
               "files_scanned": report.files_scanned, "risk_score": report.risk_score,
               "counts": report.counts, "findings": [asdict(f) for f in report.findings]}
    if args.format == "sarif":
        print(json.dumps(to_sarif(report), indent=2))
    elif args.format == "json":
        print(json.dumps(payload, indent=2))
    else:
        print(f"SAADA Security Review {report.rule_version} | files={report.files_scanned} | risk={report.risk_score}/100")
        print("Findings: " + ", ".join(f"{k}={v}" for k, v in report.counts.items()))
        for f in report.findings:
            print(f"[{f.severity.upper()}] {f.path}:{f.line} {f.rule_id}: {f.message}")
            print(f"  -> {f.recommendation}")
    return 1 if report.counts["critical"] or report.counts["high"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
