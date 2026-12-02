# SAADA Security Review

## Purpose

The built-in review engine performs a deterministic, local, read-only scan of a source
tree. It does not import or execute scanned code, make network requests, modify files,
create commits, or access cloud resources. It is intended as an additional guardrail
for developer review, not as a complete security assessment or a replacement for
independent human review.

## Run

From the repository root:

```bash
python -m saada.security_review .
python -m saada.security_review . --format json
python -m saada.security_review . --format sarif > saada-security.sarif
```

Exit status is 0 when no critical/high findings are present, 1 when at least one
critical/high finding is present, and 2 when the scan cannot start.

## Current checks

- Possible private keys, cloud API keys, embedded token assignments and plaintext
  secret values in common configuration files.
- Python calls to `eval`, `exec`, `pickle.loads`, and unsafe `yaml.load`.
- Python subprocess calls using `shell=True`.
- Selected HTTP clients configured with TLS verification disabled.
- GitHub Actions workflows using `permissions: write-all` or actions not pinned
  to a full 40-character commit SHA.
- Python parse failures, which are reported because the affected file could not be
  fully analyzed.

Findings include stable rule IDs, severity, file path, line, rationale and a
recommendation. JSON and SARIF 2.1.0 output are available for automation.

## Safety and limitations

The scanner skips symlinks, common generated/vendor directories and files larger
than 1 MB. It only reads recognized text extensions. It does not resolve dependency
vulnerabilities, prove reachability, perform data-flow analysis, inspect Git history,
validate runtime cloud/IAM configuration, test authentication against a live identity
provider, or detect every secret format. Regex and syntax-based findings can include
false positives and false negatives. Review each result in context.

A clean report is not proof that the system is secure. Before production, retain
independent security review, dependency auditing, secret scanning over repository
history, threat modeling, runtime configuration review, and controlled restore and
incident-response exercises.
