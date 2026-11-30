# SAADA

A secure, modular foundation for the SAADA project.

> Status: foundation and planning stage. No cloud resources are provisioned, no deployment is active, and no external account permissions are changed by this repository.

## Project principles

- **Security first:** least privilege, secret isolation, explicit approvals for privileged actions.
- **Verify before change:** inspect, test, and review changes before applying them.
- **Modular architecture:** keep capabilities separated behind clear interfaces.
- **Auditable operations:** document decisions, changes, and operational outcomes.
- **Human control:** production deployments and cloud IAM changes require an authorized human review.

## Repository layout

- `docs/architecture.md` — initial architecture and boundaries.
- `docs/roadmap.md` — staged implementation plan.
- `SECURITY.md` — vulnerability reporting and security rules.
- `CONTRIBUTING.md` — contribution and review workflow.
- `.github/workflows/ci.yml` — lightweight repository checks.

## Getting started

This repository contains project documentation, a minimal dependency-free Python core library, and automated CI checks. It does not yet contain an HTTP API, database, AI agent runtime, or deployable service.

1. Review the architecture and roadmap.
2. Run the core checks with `PYTHONPATH=src python3 -m unittest discover -s tests -v`.
3. Define the first user-facing capability and its acceptance criteria.
4. Implement it in a dedicated branch with tests.
5. Open a pull request and review the checks before merging.

## Cloud integration

Google Cloud integration is intentionally not configured yet. Before enabling it, identify the exact project, required APIs, billing status, runtime identity, and minimum IAM roles. Prefer workload identity federation or another short-lived credential mechanism over long-lived service-account keys. Never commit credentials, tokens, private keys, or personal data.

## License

No license has been selected yet. Until one is added, do not assume this code is available for unrestricted reuse.
