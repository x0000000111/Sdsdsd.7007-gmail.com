# SAADA privacy-first and zero-cost operating policy

## Binding defaults
1. **Local-first and data minimization.** Keep project notes, task queues, logs, and working files on a device or storage location explicitly chosen by the user. Do not copy private ChatGPT/Gemini conversations, email, contacts, files, or credentials into the repository.
2. **No provider relay by default.** Do not forward a prompt, response, attachment, or identifier between ChatGPT, Gemini, GitHub, Google, or any other provider unless the user explicitly approves that specific data flow.
3. **No fees.** Do not invoke paid APIs, hosted inference, paid Actions minutes, cloud compute, storage, domains, or subscriptions. A free tier is not a guarantee of zero cost; do not use it where billing can be triggered or upgraded automatically.
4. **No hidden work.** Do not claim continuous/background work. A local task queue may preserve tasks while the user is away, but processing requires a powered-on device and a deliberately configured local worker. No worker, daemon, schedule, or external service is enabled by this repository.
5. **Explicit consent and reversibility.** Keep integrations read-only by default. Do not change account permissions, deploy, merge, create cloud resources, enable APIs, change billing, or affect third parties without specific approval.
6. **Security.** Never store passwords, API keys, OAuth tokens, recovery codes, or service-account keys in Git, task files, logs, or chat. Use device-protected secret storage only if a future integration is explicitly approved.
7. **Transparency.** Record what is configured, what ran, what data left the device, and any cost exposure. Distinguish code prepared from code deployed or tested.

## What “work while I am away” can mean at zero cost
- The local queue tool can store and list tasks while offline.
- Actual AI reasoning while the user is away requires either a local model running on an available device, or a remote provider. Local inference has no per-request API charge but still uses device power, storage, memory, and possibly battery; remote APIs can incur charges and are excluded by this policy.
- A phone may suspend background processes to save battery. Reliable unattended local inference cannot be promised without checking the device's capabilities and OS restrictions.
- No task is processed merely because it is in the queue. A human must later review and run tasks, unless a local worker is separately installed, tested, and explicitly enabled.

## Current integration status
- The earlier draft PR #11 proposes calls to paid-capable OpenAI and Gemini APIs. It has not been merged or run. **Do not merge or run PR #11 under this zero-cost policy.**
- The earlier Google Cloud inventory PR #10 is separate and also remains unmerged; do not run its cloud workflow before its trust configuration and cost/privacy review.
- This policy and queue scaffold do not connect to consumer ChatGPT or Gemini accounts and do not import their conversation histories.
- No API keys are requested, stored, or required by the local queue.
