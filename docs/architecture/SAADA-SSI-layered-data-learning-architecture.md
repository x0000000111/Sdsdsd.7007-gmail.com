# SAADA SSI — Layered Data and Learning Architecture

**Status:** Design-only reference; no Google Cloud resources are provisioned by this document.  
**Revision date:** 2026-12-06  
**Applies to:** SAADA SSI hybrid local/cloud architecture.

## 1. Design intent

Define a layered data path for controlled ingestion, analysis, governed storage, and evidence-based learning. The architecture is local-first. Cloud processing is optional and remains disabled until a target project, cost review, data classification, security assessment, and explicit approval exist.

The phrase “self-learning” means proposing and evaluating improvements from approved, minimized datasets and test evidence. It does not mean unrestricted model training, autonomous policy changes, automatic deployment, or automatic remediation.

## 2. Logical architecture

```text
Approved sources
      |
      v
[0. Policy & identity boundary]
      |
      v
[1. Secure ingestion gateway]
      |
      v
[2. Validation / quarantine]
      |
      v
[3. CPU analysis & feature pipeline]
      |
      v
[4. Governed knowledge storage]
      |
      +------> [5. Evaluation / feedback loop]
                       |
                       v
                [6. Model registry]
                       |
                       v
                [7. Human review gate]
                       |
                       v
             Approved versioned release
```

All stages emit minimized audit events to a separately protected audit channel. Data flow between trust zones is denied unless an explicit, documented rule permits it.

## 3. Layer responsibilities and controls

### Layer 0 — Policy and identity boundary
- Establish environment identity, data classification, purpose limitation, retention, and allowed processing.
- Separate local identities from cloud identities; no credential reuse across services.
- Default-deny network and API access; least privilege for each workload.
- No cloud credentials in ordinary CI jobs.
- Maintain an explicit data-flow register and approved-source allowlist.

### Layer 1 — Secure ingestion
- Accept only explicitly approved sources and formats.
- Authenticate source and validate integrity, size, schema, timestamps, and content type.
- Rate-limit and reject malformed or unexpected input.
- Quarantine untrusted payloads; do not execute uploaded files or embedded instructions.
- Minimize or pseudonymize personal/sensitive fields before downstream processing.
- No automatic ingestion from personal devices, mailboxes, cloud drives, or third parties.

### Layer 2 — Validation and quarantine
- Apply schema validation, malware/content scanning where supported, deduplication, and provenance tagging.
- Separate rejected, quarantined, and approved records.
- Require an explicit release decision for quarantined data.
- Preserve provenance and validation outcomes without copying sensitive payloads into logs.

### Layer 3 — CPU analysis
- Start with deterministic, explainable CPU-based transformations and statistical analysis.
- Use isolated, ephemeral workers with resource limits and no unrestricted outbound network.
- Separate parsing, normalization, feature extraction, and analytical jobs.
- Version code, configuration, and transformation definitions.
- Use synthetic or minimized data for development and tests wherever possible.
- GPU acceleration is not assumed or provisioned.

### Layer 4 — Governed storage
- Separate raw quarantine, approved operational data, derived features, model artifacts, and audit records.
- Encrypt data at rest and in transit; restrict keys and access by role.
- Define retention, deletion, backup, restore, and data residency requirements before selecting a storage product.
- Keep Terraform/OpenTofu state, plans, credentials, and audit secrets separate from analytical datasets.
- Do not select or enable a paid storage service under the zero-cost default. Evaluate pricing and free-tier limits before any proposal.

### Layer 5 — Feedback and evaluation
- Build feedback from verified test outcomes, approved operator corrections, incidents, and drift reports.
- Track dataset lineage, label provenance, evaluation criteria, and known limitations.
- Use holdout datasets and regression tests to detect quality or safety regressions.
- Feedback may create a recommendation or issue; it must not directly change production configuration.

### Layer 6 — Machine-learning lifecycle
- Begin with a model-free baseline. Add ML only where a measured need justifies the complexity.
- Train only on approved, purpose-limited, minimized datasets with documented provenance and retention.
- Keep training, validation, and evaluation datasets separated to reduce leakage.
- Record model version, code commit, data snapshot reference, parameters, metrics, and evaluation date.
- Test robustness, bias, privacy leakage, data poisoning, prompt injection (if applicable), and model rollback.
- Do not send datasets to external model APIs or third-party training services without explicit approval.

### Layer 7 — Human review and release
- Require human review for model promotion, policy changes, access changes, external data movement, and production deployment.
- Approval must reference the exact artifact/version, evaluation report, target environment, risk, expected cost, and rollback plan.
- Reject or roll back models that fail quality, privacy, security, or drift thresholds.
- No autonomous self-modification of security controls or production infrastructure.

## 4. Trust zones and network posture

Recommended logical zones:
1. Local control and source-of-truth zone.
2. Ingestion/quarantine zone.
3. Processing zone.
4. Governed storage zone.
5. Evaluation/model zone.
6. Audit/administration zone.

Default policy between zones is deny. Permit only named flows with source, destination, protocol, port/API, purpose, owner, expiry, and monitoring. Avoid public ingress. Do not create VPC peering, VPN, NAT, public IPs, service endpoints, or cross-project connectivity by default.

A deny-all VPC baseline can also block legitimate service APIs; any exception requires a documented threat-model review and specific approval. Network controls must be checked alongside IAM, organization policies, DNS, routes, service perimeters, and existing project resources.

## 5. Audit and lineage

For each processing or learning run, record:
- UTC start/end time and unique run/correlation ID.
- Actor/workload identity and authorization reference.
- Source identifier and provenance reference, not raw sensitive payload.
- Schema and pipeline version; code commit and configuration fingerprint.
- Data snapshot or dataset version reference.
- Processing steps, validation counts, rejected/quarantined counts, and outcome.
- Model/version and evaluation metrics when applicable.
- Approval and release references.
- Retention and deletion status.

Audit logs should be append-only or tamper-evident, access-controlled, encrypted, and tested for retrieval. Never log credentials, tokens, private keys, or full sensitive records.

## 6. Failure handling and rollback

- Fail closed when identity, schema, provenance, policy, or integrity checks cannot be established.
- Isolate and quarantine suspicious or poisoned inputs.
- Stop model promotion when evaluation data is incomplete or metrics regress.
- Preserve a known-good pipeline/model version and a tested rollback procedure.
- Treat drift as an alert and proposed change, not permission to auto-correct.
- Record incidents and convert verified root causes into regression tests and lessons.

## 7. Phased implementation gates

**Phase A — Local design and tests:** data-flow map, threat model, schemas, synthetic fixtures, policy tests, CPU prototype. No cloud resource creation.

**Phase B — Cost/security feasibility:** choose candidate GCP services only after checking current pricing, quotas, data location, encryption/key options, IAM, network paths, and free-tier constraints. If zero-cost cannot be verified, do not provision.

**Phase C — Read-only cloud discovery:** only with an explicitly approved least-privilege identity; inventory existing resources and effective policies. No writes.

**Phase D — Isolated pilot proposal:** produce a reviewed plan and exact data-flow/cost statement. Require separate approval before provisioning or transferring any data.

**Phase E — Controlled operation:** deploy only approved components, verify effective isolation, audit retrieval, backup/restore, monitoring, and rollback. ML promotion remains human-gated.

## 8. Acceptance criteria

Do not claim this architecture is operational until evidence confirms:
- approved data sources and documented data-flow boundaries;
- validated ingestion with quarantine and provenance;
- isolated CPU processing and tested egress restrictions;
- encrypted, access-controlled, recoverable storage;
- successful end-to-end tests with synthetic/minimized data;
- auditable dataset and model lineage;
- measured model quality and privacy/security evaluation;
- human-gated release and tested rollback;
- real cloud inventory and effective-policy review, if cloud components are enabled;
- verified costs and explicit approval for any paid or external service.

## 9. Current status

This file is a design artifact only. It does not create Google Cloud resources, enable APIs or billing, configure service accounts, establish storage, upload data, train models, activate schedules, or connect external services. The current repository CI checks source and tests; it is not a live ingestion, analytics, storage, ML, or cloud drift platform.
