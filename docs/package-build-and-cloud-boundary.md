# Reproducible package build and cloud boundary

## What this pipeline does

The GitHub Actions workflow `.github/workflows/package-build.yml` builds a Python wheel and source distribution on GitHub-hosted runners. It validates distribution metadata, installs the wheel into a clean virtual environment, imports the core modules, and retains the resulting files as a 14-day workflow artifact.

This is a build-and-validation pipeline, **not a deployment**. It does not publish to PyPI, push a container image, provision Google Cloud resources, enable APIs, alter IAM, change billing, or deploy an application.

## Run locally

From the repository root:

```bash
bash scripts/build_package.sh
```

Requirements: Python 3.10+ and network access to install the isolated `build` and `twine` tools. The script creates `dist/` and `.venv-build-smoke/`; both are local build outputs and should not contain credentials.

## Run online

1. Open the repository's Actions tab.
2. Select **SAADA package build**.
3. Choose **Run workflow** on the default branch.
4. After the run succeeds, download the `saada-python-distributions` artifact.

Pull requests also run the package build so packaging errors are caught before merge. Main-branch pushes run it after merge.

## Cloud deployment remains gated

The repository's Google Cloud connector is read-only. A real deployment requires a separately approved target service and region, an authenticated deployment identity using short-lived credentials (prefer workload identity federation; do not create or commit service-account keys), explicit IAM roles, an approved cost ceiling, secret handling, HTTPS/ingress policy, health checks, rollback strategy, and a verified staging restore drill.

No Cloud Run, Cloud Build, Artifact Registry, billing, IAM, or API-enablement action is performed by this workflow. Keep production **NO-GO** until the operational and security release gates in issue #16 are independently verified and the exact deployment target and cost authorization are approved.
