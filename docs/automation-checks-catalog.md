# SAADA local automation checks catalog

Status: READ-ONLY LOCAL TOOLS — scripts are committed but have not been executed in this environment.
Branch: `saada/implementation-hardening-2026-12-03`

## Available checks

### Repository preflight
`python3 scripts/saada_preflight.py --root .`

Checks required repository files and selected migration security markers. It uses only Python's standard library and reads repository files only.

### API contract drift audit
`python3 scripts/saada_contract_audit.py --root .`

Compares OpenAPI path declarations with literal route checks in the WSGI API and tests for selected contract features (health/readiness, transitions, response envelope, idempotency header, and membership resolver integration). It is intentionally a narrow static audit, not a full OpenAPI validator.


### Security matrix consistency audit
`python3 scripts/saada_security_matrix_audit.py --root .`

Uses Python AST parsing and read-only text inspection to compare the role inventory, sensitive-action deny list, membership role names, and task transition graph. It detects static drift and mutable terminal states; it does not execute authorization code or prove database isolation.


### Identity boundary audit
`python3 scripts/saada_identity_boundary_audit.py --root .`

Checks statically whether the API is wired to the active-membership resolver, validates issuer/audience/subject checks, and flags legacy authorization from a token-embedded role claim. It does not validate cryptographic token verification or query a membership store.

### Consolidated local audit runner
`python3 scripts/run_saada_readonly_audits.py --root .`

Runs all five read-only audits sequentially and emits one JSON report. It uses only the Python standard library, launches no shell, has a 30-second per-audit timeout, and does not install packages or contact external services.

### Audit-runner unit tests
`python3 -m unittest tests.test_readonly_audit_runner`

These isolated tests mock subprocess execution and use temporary directories. They cover missing scripts, successful aggregation, nonzero exits, and timeouts. They do not execute the four underlying audits and do not establish runtime or production readiness.

### Identity-boundary audit unit tests
`python3 -m unittest tests.test_identity_boundary_audit`

Covers legacy token-role detection, missing source inputs, positive static markers, and the distinction between static source markers and runtime proof. Uses temporary source fixtures and does not contact an identity provider or database.

### Combined isolated audit-tool tests
`python3 -m unittest tests.test_readonly_audit_runner tests.test_identity_boundary_audit`

Runs the isolated test suites for the audit runner and identity-boundary checker. This is separate from the static audit runner command above.

### API contract audit unit tests
`python3 -m unittest tests.test_contract_audit`

Uses temporary OpenAPI/WSGI fixtures to test missing route detection, legacy response-envelope detection, missing inputs, and the limits of literal route extraction. It does not execute the WSGI API or validate the full OpenAPI schema.

### Combined static-audit test suites
`python3 -m unittest tests.test_readonly_audit_runner tests.test_identity_boundary_audit tests.test_contract_audit`

### Security-matrix audit unit tests
`python3 -m unittest tests.test_security_matrix_audit`

Covers expected role/state matrices, sensitive-action grant detection, terminal-state immutability, membership-role drift, and rejection of unsupported AST expressions. These tests inspect synthetic source fixtures only.

### Combined audit-tool unit tests
`python3 -m unittest tests.test_readonly_audit_runner tests.test_identity_boundary_audit tests.test_contract_audit tests.test_security_matrix_audit`

The repository includes `tests/__init__.py` so these module-qualified unittest commands resolve to this repository's test package.

## Full local read-only check sequence

```sh
python3 scripts/saada_preflight.py --root .
python3 scripts/saada_contract_audit.py --root .
python3 scripts/saada_security_matrix_audit.py --root .
```

## Suggested manual invocation

```sh
python3 scripts/saada_preflight.py --root .
python3 scripts/saada_contract_audit.py --root .
```

Run from a trusted local checkout. No package installation is needed. Review the JSON output and retain it only if it contains no secrets or private data.

## Expected current finding

Source review already indicates that the legacy WSGI API does not yet implement the canonical OpenAPI contract: it exposes a legacy health route and task list envelope, while the contract declares liveness/readiness, cursor pagination, idempotency, and task transitions. The static audit should surface these as gaps, but its output must be confirmed by running it locally.

## Safety and limitations

- No GitHub Actions workflow is triggered.
- No background schedule is configured.
- No database, cloud, identity provider, or external API is contacted.
- No source files are modified by either script.
- These scripts do not execute tests and cannot certify RLS, identity verification, concurrency, backups, or restore.
- A detected gap is a review signal, not an automatically authorized code change.

### PostgreSQL RLS migration audit
`python3 scripts/saada_rls_migration_audit.py --root .`

Performs read-only static text checks for the four expected RLS-protected tables, ENABLE/FORCE declarations, named policies, and tenant/subject predicates in USING and WITH CHECK, and flags multiple policy declarations for manual review. Missing role/grant provisioning is reported for review. This is not a SQL parser and does not prove effective database privileges or runtime isolation.

### PostgreSQL RLS migration audit unit tests
`python3 -m unittest tests.test_rls_migration_audit`

Uses synthetic SQL fixtures to check missing FORCE RLS, missing subject scope, absent migration inputs, and the role/grant review gate. It does not connect to PostgreSQL.

### Full isolated audit-tool test command
`python3 -m unittest tests.test_readonly_audit_runner tests.test_identity_boundary_audit tests.test_contract_audit tests.test_security_matrix_audit tests.test_rls_migration_audit`

Includes the synthetic-fixture tests for the PostgreSQL RLS migration audit.


### Deterministic multi-agent supervisor

Implementation: `src/saada/agents.py`.

Unit tests: `python3 -m unittest tests.test_agents`.

The supervisor coordinates a repository scout, security auditor, cost/permission guard, and release gate. It evaluates only caller-supplied evidence; it does not access the network, run commands, connect to databases, or mutate external systems. A clean result is only eligible for human review and never authorizes deployment. Tests have been added but not executed in this session.


### Expanded SAADA multi-agent review

The deterministic supervisor now coordinates eight specialists: repository inventory, security gates, cost/permission classification, membership lifecycle, privacy/telemetry, recovery readiness, dependency/supply-chain evidence, and evidence provenance. A planner creates a prioritized human-reviewed backlog. It never executes tasks. Malformed action lists and non-string action classes fail closed.

Evidence booleans are caller assertions, not independently verified test artifacts. Plans and documents must never be represented as passed runtime tests. Added tests are authored but not executed in this session.


CLI entry point: `scripts/saada_agent_review.py`. It accepts one JSON object from stdin and emits a JSON report to stdout. Exit codes: 0 eligible for human review, 1 NO-GO, 2 invalid input. It performs no file, network, subprocess, database, or cloud operations.


### Evidence provenance auditor

An eighth specialist checks 22 control-level evidence records for status, source, verifier, and SHA-256 digest format. Missing or malformed records block release. This is metadata validation only: the current agent does not retrieve artifacts, recompute hashes, or verify signatures. It cannot treat these records as cryptographic proof. The full team still never authorizes deployment.


### Evidence consistency hardening

The evidence provenance auditor now requires exactly one record per control and a corresponding positive Boolean assertion. Duplicate records block the gate even if one record says `passed` and another says `failed`. A provenance-shaped record alone cannot turn a control green. The auditor still validates metadata only; it does not fetch artifacts, recompute hashes, or verify signatures.


### Cross-report consistency validator

Implementation: src/saada/report_consistency.py; unit tests: python3 -m unittest tests.test_report_consistency.

The supervisor validates the complete eight-specialist report set. Missing or duplicate agent reports, duplicate finding codes, unknown identities, malformed fields, or a finding attributed to another specialist block release. Findings cannot be waived or downgraded by another report. A clean result remains eligible only for human review.

### Offline dependency inventory parser

Implementation: src/saada/dependency_inventory.py; unit tests: python3 -m unittest tests.test_dependency_inventory.

Accepts only caller-supplied requirements-style text and checks exact name/version pins and normalized duplicates. Rejects ranges, unpinned entries, includes/options, editable installs, VCS and direct URL requirements. It performs no filesystem reads, package installation, network access, vulnerability scan, or license scan. It is not a complete parser for Poetry/uv/Pipenv lockfiles. Tests are authored but not executed.
