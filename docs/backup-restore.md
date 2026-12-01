# Local SQLite backup and restore

This module is a local building block, not a backup service. It uses Python's
SQLite online backup API so a live database in WAL mode is not copied as a
single filesystem file.

## API

- `backup_database(source, destination) -> sha256` creates a consistent
  snapshot at a new path.
- `restore_database(backup, destination, expected_sha256=...)` verifies the
  supplied digest and SQLite integrity before restoring to a new path.

Both operations reject symlink source files and existing destinations. The
destination is built in its parent directory and published using exclusive
hard-link creation, so an existing file is never overwritten. The parent
directory must already exist. Keep the returned digest in a separately
protected record and verify it during restore.

## Operational limits

- No scheduler, daemon, network, cloud, external API, or background worker.
- No encryption is provided. Protect backup files and their digest records
  using OS-level access controls and encrypted storage appropriate to the data.
- The caller is responsible for selecting a quiescent/consistent application
  state when multiple databases must be backed up together.
- This does not implement retention, off-site copies, immutable storage, alerting,
  or disaster-recovery orchestration.
- A successful unit test is not a production restore drill. Before release,
  test recovery in an isolated directory and document measured RPO/RTO.

## Release gate

Do not promote a restored database over a live database automatically. Preserve
the original and backup, restore to a separate path, verify the digest and
integrity, run application tests, then obtain explicit human authorization
before any cutover.
