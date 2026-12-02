# Read-only database health checks

`saada.health.check_database(path)` provides a small diagnostic snapshot for
an existing SQLite database. It opens the database with SQLite `mode=ro`,
runs `PRAGMA quick_check`, and reports journal mode, user schema version,
SQLite library version, and database file size.

## Safety properties

- Does not create a database, migrate a schema, repair corruption, checkpoint
  WAL, or alter PRAGMA settings.
- Uses Linux descriptor-relative, no-follow path traversal and opens SQLite
  through `/proc/self/fd` for the already-open database. Symlinked parent
  components, symlink files, and non-regular files are rejected.
- Requires Linux `/proc/self/fd`, `O_NOFOLLOW`, `O_DIRECTORY`, and
  `dir_fd` support. Unsupported platforms fail closed rather than using
  check-then-open pathname validation.
- Bounds the SQLite busy timeout to at most 30 seconds.
- Returns a stable error code instead of exposing filesystem paths or raw
  exception text.
- This is a point-in-time check, not continuous monitoring or an alerting agent.
- Processes running under the same uid are within the trusted local security
  boundary.

## Operational use

A future supervised runtime may call this diagnostic on a bounded schedule and
combine it with process liveness, queue depth, backup age, disk capacity, and
external dependency checks. Keep liveness and readiness separate: a process
can be alive while its database is not ready.

Do not make automated repair or failover decisions from this report alone.
Preserve evidence, alert an operator, and require an approved recovery workflow.
