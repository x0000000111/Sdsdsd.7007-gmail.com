# SAADA engineering hardening notes

## Intelligence engine
- Each adapter must enforce the request deadline at the provider/transport boundary. The OpenAI Responses adapter passes a bounded timeout and sends no tools, with `store=False`.
- Consensus requires at least two successful responses with distinct configured `independence_key` values. Keys are configuration claims, not cryptographic proof; deployment review must validate providers, models, accounts and upstream dependencies.
- Text agreement is not semantic verification. Disagreement fails to human review; agreement does not prove correctness or source support.
- Provider exceptions are redacted. Adapters unable to enforce deadlines must not be used in production.

## Approval identity
- Approval issuance and consumption both pass through `ApprovalGate` and require an injected trusted reviewer verifier.
- The verifier must resolve identity and role from trusted authentication/authorization claims, never from caller-supplied request fields.
- The gate fails closed if the verifier is absent, errors, or does not return literal true.
- Approval is bound to subject, action, resource and reviewer, expires, and is single-use.
- The gate is an authorization primitive, not an execution gateway. Sensitive action handlers must call it immediately before action and have no bypass path.

## Verification limits
These are code-level changes and regression tests, not proof of runtime test success, live provider behavior, security certification, branch protection, cloud configuration or production readiness. No live model call, credential setup, external write, deployment, merge or billing action is part of this change.
