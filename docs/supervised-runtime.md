# Supervised Linux runtime foundation

This is a host-level deployment template, not evidence that SAADA is running.
It does not create a VM, cloud resource, IAM binding, firewall rule, DNS record,
TLS certificate, or billing change.

## Runtime contract

- Python 3.11+, Linux, a dedicated unprivileged `saada` account.
- Gunicorn runs two worker processes with four threads each. Requests are
  bounded by a 30-second worker timeout; graceful shutdown is bounded to 20
  seconds. systemd restarts failed processes after five seconds.
- Gunicorn binds to loopback only. Put a separately managed HTTPS reverse proxy
  in front of it; never expose this listener directly to the public internet.
- Task and audit databases are separate local SQLite files in a directory
  restricted to mode 0700; existing database files must be mode 0600 or stricter.
  The process umask is 0077 while stores are initialized.
- Startup fails closed unless project ID, Firebase Admin SDK/ADC, and an
  externally managed HMAC key of at least 32 UTF-8 bytes are available.
- Audit integrity is HMAC-protected locally. This is not immutable remote audit
  retention: export/checkpoint the audit head to an independently protected
  append-only system before production.
- Firebase tokens must contain the server-managed `saada_role` custom claim.
  Do not allow clients to set this claim. Configure MFA, tenant policy, revocation,
  and custom claims through a separately reviewed identity administration process.
- The API's `/health` endpoint is a basic process response, not a complete
  readiness or dependency probe. Production monitoring must separately verify
  identity, database integrity, audit chain, disk capacity, backup age, and
  alert delivery.

## Install on an isolated Linux host

Use a clean, dedicated host with a trusted package source and a separately
reviewed OS patching process. Example commands (review paths and ownership first):

```sh
sudo useradd --system --home /opt/saada --shell /usr/sbin/nologin saada
sudo install -d -o saada -g saada -m 0700 /opt/saada /var/lib/saada
sudo install -d -o root -g saada -m 0750 /etc/saada
python3.11 -m venv /opt/saada/venv
/opt/saada/venv/bin/pip install -r requirements-runtime.txt -r requirements-identity.txt
/opt/saada/venv/bin/pip install .
sudo install -o root -g saada -m 0640 deploy/systemd/saada.service /etc/systemd/system/saada.service
```

Create `/etc/saada/saada.env` through the host's secret-management process,
owned by root:saada with mode 0640. It must contain:

```ini
GOOGLE_CLOUD_PROJECT=your-project-id
SAADA_DATA_DIR=/var/lib/saada
SAADA_AUDIT_HMAC_KEY=<at-least-32-random-bytes-from-secret-manager>
```

Do not commit this file, paste secrets into chat, or place secrets in a world-readable
environment file. Configure Application Default Credentials for the service
account using the host's approved identity mechanism. Do not download service
account key files as a shortcut.

Then, only on an authorized host:

```sh
sudo systemctl daemon-reload
sudo systemctl enable --now saada.service
sudo systemctl status saada.service
curl --fail http://127.0.0.1:8080/health
```

The example is a manual operator runbook, not an instruction executed by this
repository automation. A successful `/health` response proves only that the WSGI
process answered; it does not prove identity login, authorization, tenant
isolation, audit export, backups, TLS, or production readiness.

## Shutdown, restart, and rollback

`systemctl stop saada` sends SIGTERM; Gunicorn allows active requests up to its
graceful timeout. `systemctl restart saada` performs a supervised restart.
Before upgrades, take a verified backup and retain the prior immutable release.
Rollback means reinstalling the prior release and verifying the database and
audit chain; never restore over a live database. Test this procedure on synthetic
data before any production use.

## Explicit production blockers

No production GO until independent review verifies: HTTPS/reverse proxy and
network controls; real Firebase tenant, MFA and custom claims; per-tenant
authorization tests; durable remote append-only audit checkpoints; encrypted
independent backups and measured RPO/RTO; disk/queue/worker monitoring and
alert delivery; restore/rollback drills; secret rotation; branch protection;
on-call ownership; capacity and failure-injection tests. This template alone
does not implement a job queue, dead-letter queue, worker leases, or task
execution gateway. SAADA remains a task API foundation, not an autonomous
execution service.
