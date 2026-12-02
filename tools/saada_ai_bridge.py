#!/usr/bin/env python3
"""Optional, manually approved calls to OpenAI and Gemini; disabled by default."""
import concurrent.futures
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROMPT = os.environ.get("SAADA_PROMPT", "").strip()
ENABLED = os.environ.get("SAADA_ENABLE_EXTERNAL_CALLS", "").lower() == "true"
OPENAI_KEY = os.environ.get("OPENAI_API_KEY", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL") or "gpt-4.1-mini"
GEMINI_MODEL = os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash"
TIMEOUT = 30
MAX_RESPONSE_BYTES = 1_000_000
MODEL_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")


def post_json(url, headers, payload):
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url, data=data,
        headers={**headers, "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                raise RuntimeError("Provider response exceeded the size limit")
            return json.loads(raw.decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"Provider returned HTTP {exc.code}") from None
    except (urllib.error.URLError, TimeoutError):
        raise RuntimeError("Provider request failed or timed out") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Provider returned an invalid response") from None


def call_openai():
    if not OPENAI_KEY:
        return {"status": "skipped", "reason": "OPENAI_API_KEY is not configured"}
    try:
        data = post_json(
            "https://api.openai.com/v1/responses",
            {"Authorization": f"Bearer {OPENAI_KEY}"},
            {"model": OPENAI_MODEL, "input": PROMPT, "max_output_tokens": 1200},
        )
        chunks = []
        for item in data.get("output", []):
            for part in item.get("content", []):
                if part.get("type") == "output_text" and part.get("text"):
                    chunks.append(part["text"])
        result = "\\n".join(chunks).strip()
        if not result:
            raise RuntimeError("Provider returned no text output")
        return {"status": "ok", "model": OPENAI_MODEL, "text": result}
    except (RuntimeError, KeyError, TypeError, ValueError) as exc:
        return {"status": "error", "reason": str(exc)}


def call_gemini():
    if not GEMINI_KEY:
        return {"status": "skipped", "reason": "GEMINI_API_KEY is not configured"}
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
        data = post_json(
            url,
            {"x-goog-api-key": GEMINI_KEY},
            {"contents": [{"parts": [{"text": PROMPT}]}],
             "generationConfig": {"maxOutputTokens": 1200}},
        )
        candidates = data.get("candidates", [])
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        result = "\\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
        if not result:
            raise RuntimeError("Provider returned no text output")
        return {"status": "ok", "model": GEMINI_MODEL, "text": result}
    except (RuntimeError, KeyError, TypeError, ValueError) as exc:
        return {"status": "error", "reason": str(exc)}


def main():
    if not PROMPT:
        print("SAADA_PROMPT is required", file=sys.stderr)
        return 2
    if len(PROMPT) > 8000:
        print("Prompt exceeds the 8000-character safety limit", file=sys.stderr)
        return 2
    if not MODEL_RE.fullmatch(OPENAI_MODEL) or not MODEL_RE.fullmatch(GEMINI_MODEL):
        print("Invalid model identifier", file=sys.stderr)
        return 2

    if not ENABLED:
        results = {
            "openai": {"status": "disabled", "reason": "External calls require explicit workflow approval"},
            "gemini": {"status": "disabled", "reason": "External calls require explicit workflow approval"},
        }
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            openai_future = pool.submit(call_openai)
            gemini_future = pool.submit(call_gemini)
            results = {"openai": openai_future.result(), "gemini": gemini_future.result()}

    report = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "external_calls_enabled": ENABLED,
        "results": results,
        "note": "Submitted prompt is intentionally excluded from the artifact.",
    }
    Path("saada-ai-bridge-results.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\\n", encoding="utf-8"
    )
    for provider, result in results.items():
        print(f"{provider}: {result['status']}")
    if ENABLED and all(r["status"] != "ok" for r in results.values()):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
