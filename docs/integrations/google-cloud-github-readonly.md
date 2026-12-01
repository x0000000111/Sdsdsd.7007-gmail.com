# Google Cloud ↔ GitHub: read-only inventory bootstrap

## Purpose

This repository can request a short-lived Google Cloud identity from GitHub Actions using Workload Identity Federation (WIF), then list the projects visible to that identity in each configured Google Cloud account.

This is an inventory-only integration. It is not a project-creation or deployment workflow.

## Current implementation boundary

- The workflow is manual-only (`workflow_dispatch`).
- GitHub Actions receives only `contents: read` and `id-token: write`.
- Authentication uses WIF; no service-account JSON key is stored in GitHub.
- Each account has a separate WIF provider and service-account identity.
- The only Google Cloud command is `gcloud projects list`.
- No project, IAM, API, billing, secret, deployment, or other cloud resource is changed.
- If an account's two repository variables are absent, its inventory job is skipped without attempting authentication.
- Project visibility depends on the permissions of the federated service account. An empty list is not proof that no projects exist.

## GitHub repository variables

Configure these under **Settings → Secrets and variables → Actions → Variables** after the corresponding Google Cloud trust relationship has been deliberately configured:

| Variable | Purpose |
|---|---|
| `GCP_ACCOUNT_1_WIF_PROVIDER` | Full WIF provider resource name for account 1 |
| `GCP_ACCOUNT_1_SERVICE_ACCOUNT` | Service-account email used for read-only impersonation in account 1 |
| `GCP_ACCOUNT_2_WIF_PROVIDER` | Full WIF provider resource name for account 2 |
| `GCP_ACCOUNT_2_SERVICE_ACCOUNT` | Service-account email used for read-only impersonation in account 2 |

These identifiers are configuration, not credentials. Do not put service-account private keys, access tokens, passwords, or recovery codes in repository variables or files.

## Repository-side policy check

A separate GitHub Actions workflow, `.github/workflows/gcp-readonly-policy.yml`, runs on pull requests that touch this integration and can also be started manually. It checks that the inventory workflow retains its pinned action revisions, manual-only trigger, minimum GitHub permissions, and project-list-only command set. This is a static policy check, not a substitute for reviewing the Google Cloud trust policy or running an authenticated inventory.

## Google Cloud administrator setup (not performed by this PR)

For each account, a Google Cloud administrator must:

1. Enable/configure the required IAM Credentials and Security Token Service capabilities if not already available. This can affect service configuration or billing, so review first.
2. Create a Workload Identity Pool and GitHub OIDC provider.
3. Map GitHub OIDC claims, including `assertion.repository` and `assertion.ref`.
4. Restrict the provider's attribute condition to this exact repository and the intended protected branch, for example:
   `assertion.repository == 'x0000000111/Sdsdsd.7007-gmail.com' && assertion.ref == 'refs/heads/main'`.
5. Grant only the service-account impersonation permission required by WIF to the narrowly scoped GitHub repository principal.
6. Grant the service account only the minimum read permission needed to enumerate projects at the intended organization/folder scope. Prefer a narrowly scoped custom read-only role; do not grant Owner, Editor, Project Creator, IAM Admin, or billing roles.
7. Review organization policies and audit logging before use.

The exact pool/provider names, organization/folder scope, and least-privilege role depend on each account's existing Google Cloud hierarchy. Do not copy identifiers between accounts unless verified.

## Run and verify

After both accounts are configured, open **Actions → Google Cloud read-only project inventory → Run workflow** on `main`.

Review the run summary and confirm each account's output independently. A skipped job means its repository variables are absent. An authentication failure means the trust configuration or permissions need review. A successful empty result means only that the authenticated identity could not see any projects.

## Safety and release gates

- This PR does not configure Google Cloud or prove that either account is connected.
- Do not merge or run until the WIF trust conditions and read-only permissions have been independently reviewed.
- Project creation is deliberately out of scope. It requires a separate reviewed change, a verified absence of an existing QQQ project, confirmed ownership/billing context, and explicit approval.
- Do not add secrets to workflow logs, artifacts, issues, or pull-request comments.
- No production readiness is implied by this inventory workflow.
