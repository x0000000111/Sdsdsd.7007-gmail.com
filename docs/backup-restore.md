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
protected record and verify it during restore. Restore rejects backup files that
are group- or other-writable: the verified bytes must not be mutable by another
local account between digest verification and SQLite reading. Processes sharing
the same uid remain inside the documented trusted boundary.

## Filesystem security model

- Requires Linux, `/proc/self/fd`, `O_NOFOLLOW`, `O_DIRECTORY`, and
  descriptor-relative filesystem operations. Unsupported platforms fail
  closed; there is no pathname-only fallback.
- Every parent component is opened relative to an already-open directory
  descriptor without following symlinks. SQLite reads from a proc-fd path to
  the already-open database descriptor, preserving the selected inode if the
  caller-visible path is renamed or replaced.
- Temporary output is created relative to the pinned destination directory,
  opened with exclusive/no-follow flags, and published from its open file
  descriptor with no-overwrite hard-link semantics. The file and parent
  directory are fsynced.
- Group/other-writable non-sticky destination parents are rejected. Sticky
  directories such as `/tmp` are supported. Processes running under the same
  uid are considered within the trusted local security boundary.
- These guarantees depend on Linux procfs and filesystem hard-link/fsync
  semantics. Filesystems with unusual semantics may reject operations; such
  failures are surfaced rather than falling back to unsafe path operations.
- Explicitly named mount points are traversed as ordinary directory components;
  this helper does not impose a single-filesystem or mount-namespace boundary.
  If mount isolation is required, enforce it in the runtime.
- Hard links must be supported by the destination filesystem. Cross-filesystem
  publication is not attempted; the operation fails closed.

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
