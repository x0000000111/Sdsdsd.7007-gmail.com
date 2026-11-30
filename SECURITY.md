# Security Policy

## Reporting a vulnerability

Do not publish exploit details, credentials, personal data, or an unpatched vulnerability in a public issue. Contact the repository owner through a private channel and include:
- affected component and version/commit;
- impact and prerequisites;
- safe reproduction steps;
- suggested mitigation, if known.

Allow time for triage and remediation before public disclosure.

## Security requirements

- Never commit passwords, API keys, OAuth tokens, private keys, certificates, or service-account JSON.
- Use repository/environment secrets or a managed secret store; prefer short-lived credentials.
- Apply least privilege and review permissions periodically.
- Require review for changes to authentication, authorization, IAM, workflows, and deployment configuration.
- Pin third-party CI actions to full commit SHAs before production use.
- Keep dependencies updated and review security advisories.
- Avoid logging secrets, access tokens, or unnecessary personal data.
- Treat external input and tool output as untrusted.
- Do not run unreviewed scripts with production credentials.

## Scope and status

This policy describes intended project practice. It does not imply that automated security scanning, production monitoring, or cloud protections are currently configured.
