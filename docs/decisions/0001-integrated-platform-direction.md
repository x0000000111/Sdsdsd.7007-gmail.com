# 0001 — Integrated assistant and orchestration platform

- **Status:** accepted
- **Date:** 2026-11-30
- **Context:** SAADA needs a coherent direction that combines a personal assistant experience with specialized, coordinated capabilities rather than disconnected tools.
- **Options considered:**
  - A personal assistant only.
  - A collection of independent specialized agents.
  - An integrated platform with a central coordinator, assistant experience, and separately governed specialist agents.
- **Decision:** Build SAADA as an integrated assistant and orchestration platform. A central coordinator owns task planning and lifecycle; specialist agents and external integrations are added behind explicit interfaces and least-privilege policy gates.
- **Consequences:**
  - Start with deterministic, testable task and policy primitives before introducing model-driven autonomy.
  - Keep task state in memory until persistence, retention, and privacy requirements are approved.
  - Require explicit authorization and human approval for privileged external actions, including cloud IAM changes, deployments, payments, and destructive data operations.
  - Do not claim background execution, self-learning, or cloud connectivity until those capabilities are implemented and verified.
- **Review trigger:** Revisit when initial user workflows, data classification, operating budget, and deployment environment are defined.
