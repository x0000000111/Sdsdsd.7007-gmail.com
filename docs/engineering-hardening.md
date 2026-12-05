# SAADA engineering hardening notes

## Intelligence engine
- Each adapter must enforce the request deadline at the provider/transport boundary. The OpenAI Responses adapter passes a bounded timeout and sends no tools, with `store=False`.
- Consensus is only eligible when successful responses carry at least two distinct configured `independence_key` values. These keys are configuration claims, not cryptographic proof that providers are independent; deployment review must verify vendor, model, account, retrieval and upstream dependencies.
- Exact/normalized text agreement is not semantic verification. Disagreement fails to human review; agreement does not prove correctness or evidence support.
- Provider exceptions are redacted. Timeout is a bounded request parameter; adapters that cannot enforce deadlines must not be registered for production use.

## Approval identity
- The approval gate requires an injected trusted reviewer verifier. The verifier must resolve reviewer identity and role from a trusted authentication/authorization source, not request payload fields.
- The gate fails closed if verifier is absent, errors, or does not return literal true.
- Approval remains bound to subject, action, resource and reviewer, expires, and is single-use.
- The gate is an authorization primitive, not an execution gateway. Sensitive action handlers must call it immediately before the action and must not have alternate bypass paths.

## Verification limits
The repository changes are code-level hardening and regression tests. They are not proof of successful runtime tests, live provider behavior, security certification, branch protection, cloud configuration or production readiness. No live model call, credential setup, external write, deployment, merge or billing action is part of this change.
