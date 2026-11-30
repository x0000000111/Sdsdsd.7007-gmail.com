# 0001 — Integrated assistant and orchestration platform

- **Status:** accepted
- **Date:** 2026-11-30
- **Context:** SAADA needs a coherent direction combining an assistant experience with specialized, coordinated capabilities.
- **Options considered:**
  - A personal assistant only.
  - A collection of independent specialist agents.
  - An integrated platform with a central coordinator and separately governed specialist capabilities.
- **Decision:** Build SAADA as an integrated assistant and orchestration platform. The coordinator owns task planning and lifecycle; specialist capabilities and external integrations remain behind explicit interfaces and least-privilege policy gates.
- **Consequences:**
  - Begin with deterministic, testable primitives before introducing model-driven autonomy.
  - The repository now contains local task persistence, a development API, and local approval/audit persistence prototypes.
  - These local prototypes do not establish production identity, authorization, tamper-proof audit, or cloud execution.
  - Require explicit human authorization for privileged external actions, including cloud IAM changes, deployments, payments, and destructive operations.
  - Do not claim background execution, self-learning, or cloud connectivity until implemented and independently verified.
- **Review trigger:** Revisit when user workflows, data classification, operating budget, identity provider, and deployment environment are defined.
