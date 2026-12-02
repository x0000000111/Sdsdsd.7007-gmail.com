# SAADA autonomous automation policy and operating loop

Status: SAFE AUTOMATION DESIGN — one local read-only preflight script has been added; no scheduled runner, CI workflow, cloud service, database, or background agent was enabled.
Branch: `saada/implementation-hardening-2026-12-03`

## 1. Autonomy boundary

SAADA may autonomously inspect repository files, calculate local static checks, produce reports, and identify gaps. It must stop before any operation that can affect external state, incur cost, disclose data, or change access.

### Allowed without additional approval
- Read repository source, tests, migration files, and documentation.
- Run a standard-library-only local static preflight against a checked-out repository.
- Generate local reports from synthetic or non-sensitive repository metadata.
- Propose patches on the existing implementation branch, then verify that the exact file content was committed.
- Compare documented requirements and report unresolved release gates.

### Always requires separate, specific approval
- GitHub Actions execution, hosted runners, scheduled workflows, paid artifacts, or third-party CI.
- Installing packages, pulling container images, starting services, or using compute/storage that may cost money.
- Connecting to any database, including a claimed disposable one, until target, cost, and isolation are verified.
- SQL writes, migrations, role/grant/policy changes, data deletion, backup/restore execution.
- Cloud resource creation, IAM, secrets, billing, deployment, DNS, external API calls, notifications, or production traffic.
- Merging, releasing, or changing branch protection and repository settings.

A broad request for autonomy never overrides the zero-fee and read-only-by-default rules.

## 2. Implemented local preflight

Entry point: `scripts/saada_preflight.py`

Run from a local checkout:

```sh
python3 scripts/saada_preflight.py --root .
```

Properties:
- Python standard library only.
- Reads required paths and selected migration text.
- Makes no network connections.
- Does not read credentials or environment variables.
- Does not import application modules, execute SQL, run tests, or modify files.
- Emits machine-readable JSON and a nonzero exit status when required files are missing.

Interpretation:
- `STATIC_CHECKS_ONLY` means only that the configured static checks found no missing files or required markers.
- `REVIEW_REQUIRED` means a required file or migration marker needs attention.
- Neither result proves PostgreSQL behavior or production readiness.

## 3. Recommended autonomous operating loop

1. **Discover:** inspect branch head, changed files, relevant specs, and current release gates.
2. **Classify:** label each candidate action as read-only, local-only, external-write, or potentially billable.
3. **Preflight:** run only the standard-library static repository checker in a user-controlled local checkout.
4. **Reconcile:** compare code and documentation; create a concise gap report with evidence and unknowns.
5. **Patch:** make narrowly scoped documentation or pure-code changes on the approved working branch only.
6. **Verify:** fetch every changed file from GitHub and compare the returned content/hash with the intended artifact.
7. **Gate:** stop at unresolved identity, membership bootstrap, RLS, real database integration, restore, observability, cost, or security gates.
8. **Report:** distinguish verified repository changes from tests not run and services not deployed.

The loop is invoked manually in this phase. It is not a persistent agent and does not continue after a chat ends.

## 4. Automation maturity levels

| Level | Capability | Current status |
|---|---|---|
| A | Repository inspection and static preflight | Script added; not executed here |
| B | Local unit tests with pinned dependencies | Existing tests; execution not verified |
| C | Disposable PostgreSQL integration tests | Design only; no safe target verified |
| D | Isolated backup/restore drill | Design only; no drill run |
| E | Cost-controlled CI and scheduled automation | Not enabled; requires cost and workflow approval |
| F | Production deployment and autonomous operations | Prohibited until separate explicit approval and release gates |

## 5. Fail-closed triggers

Stop and report rather than guessing if:
- Branch head differs from the expected reviewed commit.
- A required file, migration, test, or contract is missing.
- Identity token verification or authoritative membership lookup is not integrated.
- Runtime role ownership or BYPASSRLS/SUPERUSER status is unknown.
- RLS policy behavior is not proven using a non-owner role against PostgreSQL.
- A test target cannot be proven disposable and zero-cost.
- A workflow may provision resources or trigger billable services.
- A proposed change weakens authorization, auditability, isolation, or data retention.
- A request would require secrets, production data, or third-party side effects.

## 6. Current status

- Local static preflight script committed to the working branch.
- No CI workflow or schedule added.
- No Actions run triggered.
- No package installation or test execution performed.
- No database, cloud, IAM, billing, deployment, or production changes.
- Production remains NO-GO pending evidence listed in the release-gate documents.

## 7. Next safe improvements

1. Review and unit-test the preflight script in a local zero-cost environment.
2. Add static contract checks for API routes and OpenAPI consistency.
3. Add policy/role matrix consistency checks that inspect source text only.
4. Add machine-readable release-gate inventory and report generation.
5. Only after explicit approval, evaluate a CI runner with a verified zero-cost ceiling and no provisioning permissions.
