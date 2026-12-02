# SAADA dual-target deployment architecture (design only)

Status: proposal; not deployed; production remains NO-GO.

## Goals and non-goals

This document defines a safe deployment shape for both Google Compute Engine (VM) and Cloud Run. It does not provision resources, enable APIs, change IAM, configure billing, create secrets, or deploy services. No service-account key files are required or permitted.

The existing supervised runtime is a Linux/Gunicorn/systemd template. The existing application uses local SQLite task and audit stores and requires Firebase ID-token verification plus an externally managed HMAC key. The internal engine is in-process, read-only by default, and its queue/audit are memory-only.

## Target topology

- **Cloud Run:** one containerized SAADA API revision, private ingress by default, dedicated runtime service account, minimum instance count zero unless an explicitly approved availability requirement says otherwise. Do not rely on the container filesystem for durable state.
- **Compute Engine VM:** dedicated Linux VM, dedicated VM service account, OS Login/IAP or an approved administrative access path, firewall limited to the HTTPS proxy/load balancer and management path. Run the existing systemd unit as the unprivileged `saada` OS user; Gunicorn remains bound to loopback.
- **Shared managed dependencies:** durable task store, durable audit/checkpoint store, secret manager, centralized logs/metrics/alerts, and independent encrypted backups. Select concrete products and regions only after data residency, recovery, cost, and access requirements are approved.
- **Identity:** keep Firebase end-user authentication separate from Google Cloud workload identity. Each runtime obtains ADC from its attached service account. Never ship service-account JSON keys.

## Workload identities and least privilege

Create separate identities only after inventorying existing service accounts and IAM bindings:

| Identity | Intended use | Permission boundary |
| --- | --- | --- |
| `saada-cloudrun-runtime` | Cloud Run revision | Only access to the selected database, audit sink, and named secrets required at runtime |
| `saada-vm-runtime` | VM workload | Same narrow application permissions, scoped to the VM workload |
| deployer identity | Human/CI deployment | Deployment permissions only; `iam.serviceAccounts.actAs` only on the specific runtime identities |
| administrator | Initial infrastructure setup | Human-controlled, MFA-protected, audited; not used by application processes |

Do not grant project-wide Owner or Editor to runtime identities. Do not remove any existing binding until the principal, inherited bindings, active dependencies, and a tested replacement have been verified. Prefer resource-level IAM bindings over project-wide grants. Exact roles must be chosen after the database, secret, audit, and deployment products are selected; this document intentionally does not guess role names.

## Persistence and consistency

The current SQLite implementation is suitable only for a single host/local development or a carefully bounded single-VM deployment with verified local backup and restore. It is not a shared durable store for multiple Cloud Run instances and must not be mounted as an ad hoc shared filesystem.

Before enabling both targets:
1. Define a storage interface and migrate task and audit repositories to a managed transactional database with tenant-aware authorization.
2. Make audit events append-only at the application boundary and export signed/HMAC-protected checkpoints to independently controlled retention.
3. Store HMAC material and other secrets in a managed secret store; grant access to named secrets only.
4. Test concurrent writes, idempotency, retention, backup restore, and tenant isolation.
5. Do not run active-active writers against separate local SQLite databases.

## Cloud Run-specific requirements

- Build a reproducible, non-root container; pin dependencies and scan the image.
- Bind to the platform-provided port and handle SIGTERM/graceful shutdown.
- Use a dedicated runtime service account and ADC; no key file.
- Keep ingress private until HTTPS/authentication and authorization boundaries are independently reviewed.
- Configure concurrency, CPU/memory, timeout, max instances, and scaling only from load tests and cost approval.
- Externalize all durable state; assume instances can stop at any time.
- Emit structured logs and metrics without tokens, secrets, or personal data.

## VM-specific requirements

- Use a dedicated supported Linux image and patching process.
- Attach only the `saada-vm-runtime` identity; disable unnecessary metadata scopes and avoid downloadable keys.
- Apply the existing hardened systemd template, private data paths, OS-level least privilege, and loopback-only Gunicorn binding.
- Put a separately managed HTTPS reverse proxy/load balancer in front; restrict firewall ingress.
- Configure disk encryption, independent encrypted backups, restore drills, monitoring, and log export.
- Document SSH/IAP access, OS Login, incident response, and rollback.

## Release sequence

1. Inventory project, service accounts, IAM policy (including inherited grants), enabled APIs, network, billing budget, and existing resources. Read-only review only.
2. Approve data classification, region, expected traffic, RPO/RTO, cost ceiling, and ingress model.
3. Implement storage abstraction and managed persistence; add migration and rollback tests.
4. Define Terraform or equivalent reviewed infrastructure-as-code with separate dev/staging/prod environments. Plan output must be reviewed before apply.
5. Create least-privilege runtime identities and resource-scoped bindings; verify effective permissions.
6. Deploy staging VM and Cloud Run independently; run authentication, authorization, tenant-isolation, audit, backup/restore, failure, and load tests.
7. Complete independent security review and written release approval for exact image/commit and environment.
8. Roll out production gradually with tested rollback and on-call ownership.

## Go-live blockers

Production remains **NO-GO** until all are evidenced:
- durable managed persistence replacing local SQLite for Cloud Run and any multi-instance use;
- remote append-only audit checkpoints and independently controlled retention;
- Firebase tenant/MFA/custom-claim/revocation configuration and negative authorization tests;
- HTTPS, ingress restrictions, network policy, and secret rotation;
- encrypted independent backups with measured RPO/RTO and successful restore drill;
- monitoring and tested alert delivery for service, database, audit, disk, backup age, and latency;
- dependency/image scanning, pinned builds, branch protection, independent security review;
- documented cost budget, capacity limits, on-call owner, incident runbook, and rollback.

## Operator safety

All cloud changes are intentionally excluded from this design commit. Do not execute `gcloud`, Terraform apply, IAM mutations, API enablement, billing changes, or deployment commands based solely on this document. First complete the read-only inventory and approve a concrete implementation plan.
