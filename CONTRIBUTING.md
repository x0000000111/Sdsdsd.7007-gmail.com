# Contributing to SAADA

## Workflow

1. Create a focused branch from the default branch.
2. Keep changes small and explain the user or operational value.
3. Add or update tests when behavior changes.
4. Run the available checks locally.
5. Open a pull request with scope, validation evidence, risks, and rollback notes.
6. Wait for review and required checks before merging.

## Commit guidance

Use concise messages such as:
- `feat: add account settings endpoint`
- `fix: validate uploaded file type`
- `docs: clarify deployment prerequisites`
- `test: cover authorization failures`

## Pull request checklist

- [ ] Scope and acceptance criteria are clear.
- [ ] Tests or an explanation for why none are needed are included.
- [ ] No secrets or sensitive personal data are included.
- [ ] Security, privacy, and accessibility implications are considered.
- [ ] Documentation is updated.
- [ ] Deployment and rollback implications are stated.

## Review expectations

Review correctness, maintainability, security, privacy, and operational impact. Never approve a privileged cloud or production change solely because a workflow is green.
