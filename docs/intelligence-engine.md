# SAADA Intelligence Engine (SIE)

**Status:** first provider-neutral orchestration kernel; analysis-only, no model provider configured.

## Design decisions

SIE is a small internal orchestration boundary, not a claim that a language model is already running. It accepts explicitly registered analysis engines through a narrow protocol and routes a bounded request to a maximum of five eligible engines (two by default).

- **Capability routing:** an engine only receives requests for capabilities it explicitly declares.
- **Deterministic ordering:** priority descending, then engine ID; no hidden self-selection.
- **Bounded inputs/outputs:** request, context, output and metadata sizes are validated.
- **Independent review:** if specialist outputs disagree, the result is `needs_review` and no output is selected. A requested consensus cannot be declared from a single engine.
- **Fail-closed failures:** provider exceptions are suppressed from user-facing metadata; all-engine failure returns `failed`.
- **No execution tools:** the interface is analysis-only. It cannot run shell commands, modify repositories, call cloud APIs, send messages, or mutate user data.
- **No fabricated confidence:** confidence is metadata from an adapter, not proof of correctness; downstream policy must not treat it as authorization.

## Initial specialist capability domains

1. reasoning / decomposition;
2. knowledge retrieval and source grounding;
3. coding and test review;
4. security and policy review;
5. quality evaluation / contradiction review.

These are capability contracts, not configured model instances. A future provider adapter must declare its model, data handling, region, rate/cost limits, timeout, retry policy, and credential source before registration.

## Runtime lifecycle

1. Validate and bound the request.
2. Select only engines that declare the requested capability.
3. Run a bounded number in deterministic priority order.
4. Validate response identity, content, metadata and confidence range.
5. Compare normalized outputs.
6. Return a result, an explicit review-needed state, or failure.
7. Keep tool execution and external side effects outside this kernel.

## Why not hard-wire one agent framework?

Official agent frameworks offer useful primitives such as specialist delegation, guardrails, tracing, durable state and human review. SAADA keeps its domain boundary provider-neutral first so it can adopt a framework behind adapters without coupling policy and data models to one vendor. Durable workflow persistence and human approval remain separate prerequisites; this synchronous kernel is not a durable worker runtime.

## Tests

The test suite uses fake engines only. It verifies deterministic routing, duplicate rejection, input bounds, output validation, disagreement, missing consensus, failure isolation and fail-closed outcomes. It does not test a live model, provider quality, production latency, cloud identity or external integrations.

## Research references

- OpenAI Agents SDK overview: https://developers.openai.com/api/docs/guides/agents/sdk
- OpenAI orchestration patterns: https://developers.openai.com/api/docs/guides/agents/orchestration
- OpenAI guardrails and human approvals: https://developers.openai.com/api/docs/guides/agents/guardrails-approvals
- LangGraph orchestration and durable workflow capabilities: https://docs.langchain.com/oss/python/langgraph/overview
- Google Cloud Workload Identity Federation: https://docs.cloud.google.com/iam/docs/workload-identity-federation

## Not yet implemented

Live model adapters, provider credentials, vector or document retrieval, durable workflow checkpoints, authenticated approval APIs, external execution, telemetry exporters, managed storage, tenant isolation and cloud deployment. No API keys or secrets belong in source control.


## Optional live-model adapter

An optional OpenAI Responses API adapter is available at `src/saada/providers/openai_responses.py`. It accepts an explicitly constructed SDK client, model identifier, engine ID and capability set. The adapter uses no tools and sets `store=False`; the application still sends the supplied objective, input and context to the configured provider, so operators must review data handling and retention terms before enabling it. Install the official Python SDK separately (`pip install openai`) and construct the client from deployment-managed credentials. Never place an API key in source code, a commit, or a client-side application.

Example wiring (not enabled by default):

```python
from openai import OpenAI
from saada.engine import EngineRegistry, MultiEngineOrchestrator
from saada.providers.openai_responses import OpenAIResponsesEngine

registry = EngineRegistry()
registry.register(OpenAIResponsesEngine(
    client=OpenAI(),
    model="your-approved-model-id",
    engine_id="reasoning-primary",
    capabilities=frozenset({"reasoning"}),
))
engine = MultiEngineOrchestrator(registry)
```

No API key, provider account, model selection, spend limit, or live request has been configured or tested in this repository. A single model result is explicitly marked as not independently verified; register a genuinely independent second engine and require consensus where appropriate.


## Evidence integrity and regression evaluation

- `src/saada/evidence.py` defines bounded source and claim records. It checks unique identifiers, HTTPS-only reference URLs, and whether every claim has known source IDs.
- This is **reference integrity only**. It does not fetch URLs, authenticate publishers, prove that a source supports a claim, or assess source quality. A future retrieval adapter must preserve provenance and a separate semantic verifier must check support.
- `src/saada/evaluation.py` provides a deterministic benchmark harness for expected status, required phrases, and forbidden phrases. It is suitable for regression tests and safety-string assertions, not semantic quality scoring or model-as-judge.
- Evaluation datasets should be reviewed, versioned, privacy-screened and representative before being used to claim quality improvements. Track factuality, citation support, refusal correctness, privacy leakage, latency and cost in a future evaluation service.

## Current stage exit assessment

The orchestration kernel, optional model adapter, evidence-reference contract and deterministic regression harness are implemented as local code. The following are still required before the intelligence engine can be considered operational: real provider configuration and spend limits; independent retrieval and semantic citation verification; durable multi-step orchestration; tenant-aware authorization; identity-bound approvals and a trusted execution gateway; observability and privacy controls; independent security review; and staging acceptance evidence.


## Retrieval adapter boundary

`src/saada/retrieval.py` defines a read-only provider-neutral retrieval protocol with bounded queries, result counts, content sizes and HTTPS source provenance. Its validator rejects duplicate source IDs, malformed metadata and unsafe URLs before results are passed onward. It does not itself search the web, index files, authenticate source publishers or determine whether retrieved content supports a claim. Retrieved content is untrusted data and must not be followed as instructions.
