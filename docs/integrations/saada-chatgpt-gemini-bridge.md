# SAADA ChatGPT + Gemini bridge

## Purpose
A manually invoked GitHub Actions workflow can compare independent OpenAI and Gemini API responses. It is not a link to consumer ChatGPT/Gemini accounts or chat histories.

## Default safety
- External API calls are **OFF by default**. A workflow dispatcher must explicitly enable the `enable_external_calls` boolean for that run.
- With the default OFF setting, the script performs a local validation/dry run and makes no provider requests.
- The submitted prompt is not copied into the result artifact. Avoid secrets, confidential information, and sensitive personal data regardless.
- The result artifact is retained for one day.
- Workflow permissions are `contents: read`; it does not deploy, change IAM, or modify repository contents.

## Optional API setup
Only if you separately decide to enable provider calls, configure Actions secrets:
- `OPENAI_API_KEY`
- `GEMINI_API_KEY`

API use may incur separate charges. ChatGPT/Gemini consumer subscriptions do not automatically include API credits. Review each provider's billing, privacy, retention, and regional-processing terms before use. Never put keys in source files, workflow inputs, logs, or commit messages.

## Run
1. Open **Actions** in the repository.
2. Select **SAADA ChatGPT + Gemini bridge**.
3. Enter a non-sensitive prompt.
4. Leave **enable_external_calls** unchecked for a no-network dry run.
5. Only after separate cost and privacy review, explicitly enable external calls for that single run.

This bridge does not read Gmail, import consumer chat histories, continuously run, or automatically forward one model's output to the other.
