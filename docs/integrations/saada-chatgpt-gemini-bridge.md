# SAADA ChatGPT + Gemini bridge

## Purpose
A manually invoked GitHub Actions job sends one explicitly submitted prompt independently to the OpenAI Responses API and the Google Gemini generateContent API. It saves both outputs as a short-lived workflow artifact for comparison.

This is an API integration, not a link to the consumer ChatGPT or Gemini chat histories. It does not sign into either consumer account, read Gmail, import past conversations, synchronize chat histories, or make either model control the other.

## Required GitHub configuration
In the repository settings, add these Actions secrets:

- `OPENAI_API_KEY`: an OpenAI API key authorized for API use and billing.
- `GEMINI_API_KEY`: a Gemini API key authorized for the Generative Language API.

Optional Actions variables:
- `OPENAI_MODEL` (default: `gpt-4.1-mini`)
- `GEMINI_MODEL` (default: `gemini-2.5-flash`)

Never put keys in source files, workflow inputs, commit messages, issue comments, or logs. Do not send keys to ChatGPT. API use may incur provider charges according to each provider's account and billing settings.

## Run
1. Open **Actions** in the GitHub repository.
2. Select **SAADA ChatGPT + Gemini bridge**.
3. Choose **Run workflow** and submit a non-sensitive prompt.
4. Open the completed run and download the `saada-ai-bridge-results` artifact.

The workflow is manual-only, grants `contents: read`, and retains the result artifact for seven days. The prompt is sent to both providers; each provider receives the same submitted text independently. No model output is automatically forwarded to the other model or committed to the repository.

## Safety and limitations
- Do not submit passwords, API keys, personal secrets, confidential records, or sensitive personal data.
- The GitHub workflow does not create cloud resources, alter IAM, change billing, deploy a service, or modify repository contents.
- The bridge is not a continuously running service. It runs only when a user manually dispatches the workflow.
- A successful code commit does not prove that API secrets are configured or that either provider call has succeeded.
- OpenAI API access and ChatGPT consumer subscriptions are separate products; Gemini API access and the Gemini consumer app/account are also distinct.
- Review provider retention, privacy, regional processing, and billing terms before sending real data.
