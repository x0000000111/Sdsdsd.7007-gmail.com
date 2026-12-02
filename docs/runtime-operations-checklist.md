# Runtime operations checklist

Use this checklist only on an explicitly authorized, isolated Linux host.

- [ ] Dedicated unprivileged service account and locked-down data directory.
- [ ] HTTPS reverse proxy, certificate renewal, firewall and network policy reviewed.
- [ ] Firebase tenant, MFA, token revocation and server-issued role claims tested.
- [ ] Cross-user and cross-tenant negative authorization tests pass.
- [ ] HMAC key held outside source control and rotated through an approved process.
- [ ] Audit head checkpoint exported to independently protected append-only storage.
- [ ] Encrypted independent backups, retention and restore drill verified.
- [ ] RPO/RTO measured with representative synthetic data.
- [ ] Disk, process, DB, audit, backup-age and latency alerts tested end-to-end.
- [ ] Shutdown, restart, worker failure, disk-full and dependency-outage scenarios tested.
- [ ] On-call owner, incident runbook, capacity limits and rollback release recorded.
- [ ] Independent security review and release approval for exact commit/environment.

Do not mark an item complete from configuration presence alone. Attach observed
test evidence and timestamp for each item. Production remains NO-GO while any
critical control is unverified.
