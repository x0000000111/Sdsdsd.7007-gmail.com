# Safe legacy task migration

The secure-core task schema is tenant-scoped. Earlier SAADA prototypes used an unscoped schema with task description, state and priority fields, while the secure-core schema adds owner and creation-time fields.

Migration policy:
- Never discard an unrecognized legacy row.
- Preserve every legacy row as JSON in `legacy_tasks_quarantine` before dropping the renamed source table.
- Map only rows with usable task identifiers and titles into the new task table.
- Assign rows without a trusted owner to `__legacy_unassigned__`; never expose them through a normal authenticated owner query.
- Synthesize a migration timestamp only when the old schema has no creation timestamp.
- Keep the full original row, including fields not represented in the new schema, in quarantine for later reviewed conversion.
- Run the migration transactionally. Any failure rolls back the rename, copy, and drop together.

This change is not a substitute for a production migration rehearsal. Before using a real database, take an independent backup, compare source and quarantine row counts, validate the recovered dataset, and test restoration in an isolated copy. Do not delete quarantine records until a separately reviewed retention and conversion process is approved.
