# SAADA SSI Dual-Engine Validation and Evidence Reuse

## Purpose
Reduce repeated verification work without weakening correctness. The design uses two independent validation paths in parallel and treats historical results as reusable evidence only when their complete input identity matches.

## Execution paths
- **Engine A — structural validation:** checks the event envelope, required fields, unexpected fields, identifiers, and UTC timestamp shape.
- **Engine B — policy validation:** checks synthetic-only provenance, privacy and transfer flags, schema version, record-count consistency, and approval gates.
- Both execute concurrently. Acceptance is fail-closed: both must pass. A disagreement or an engine error must result in quarantine/failure, never automatic acceptance.
- The current Python implementation is an initial reference implementation. The schema file remains the normative event contract; full JSON Schema 2020-12 validation is a separate acceptance gate still to be added.

## Historical evidence and cache identity
A reusable evidence key is derived from:
1. Canonical event content SHA-256.
2. Schema version.
3. Exact code revision.
4. Both engine versions.

A historical record is eligible for reuse only if its key matches exactly and it is complete with a terminal status. A cache hit is a performance hint and must not bypass current structural and policy validation. Any input, schema, code, or engine change invalidates the evidence key.

## Synchronization and integrity
- Each engine reports its own pass/fail status and findings.
- The combined decision records both outputs, agreement, and fail-closed behavior.
- Results must be associated with the same event digest and evidence key.
- Duplicate event IDs are quarantined by the ingestion simulator.
- UTC timestamps and immutable commit references are used for traceability.
- Failed and superseded evidence is retained as history; it is never silently rewritten as success.

## Safe parallelism
Independent read-only validation tasks may run concurrently. Shared mutable state, writes, deployments, identity changes, network changes, billing actions, and external data movement are excluded from this phase. Concurrency must not create additional cloud resources or paid services.

## Acceptance gates before cloud consideration
1. All unit and policy tests pass.
2. Full JSON Schema 2020-12 validation is implemented and tested against positive and negative fixtures.
3. Both engines reject privacy violations, unapproved sensitive actions, malformed provenance, duplicate IDs, and inconsistent counts.
4. Evidence-key invalidation is demonstrated for event, schema, code, and engine-version changes.
5. Failure injection confirms fail-closed behavior when either engine errors or disagrees.
6. A human reviews the evidence and explicitly approves any later environment-specific cloud assessment.

## Current status
The dual-engine helper and its unit tests are committed to the feature branch. CI runs are the authoritative next verification step. This document describes the intended local/offline model; it does not claim that local simulation has been run on the user's device, that a persistent cache has been deployed, or that any cloud resources or services exist.
