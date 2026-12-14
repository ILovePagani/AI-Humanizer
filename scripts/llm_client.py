#!/usr/bin/env python3
"""Provider-agnostic BYOK LLM client (stdlib only).

Providers: openrouter, openai, anthropic. Keys come from the caller
(env vars in the CLI, browser localStorage in the website JS port).
The transport is injectable so tests never touch the network.
"""
import json
import urllib.error
import urllib.request

PROVIDERS = {
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
}
ENV_KEYS = {
    "openrouter": "OPENROUTER_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
}
DEFAULT_MODELS = {
    "openrouter": "openai/gpt-4o-mini",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-latest",
}


class LLMError(Exception):
    pass


def _urllib_transport(url, headers, payload):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        raise LLMError(f"provider returned HTTP {e.code}: {body}") from e
    except urllib.error.URLError as e:
        raise LLMError(f"network error reaching provider: {e.reason}") from e


class LLMClient:
    def __init__(self, provider, model=None, api_key=None, transport=None):
        if provider not in PROVIDERS:
            raise LLMError(f"unknown provider {provider!r}; choose from {sorted(PROVIDERS)}")
        self.provider = provider
        self.model = model or DEFAULT_MODELS[provider]
        self.api_key = api_key
        self.transport = transport or _urllib_transport
        self.calls_made = 0

    def rewrite(self, system, user, max_tokens=4096, temperature=0.5):
        if not self.api_key:
            raise LLMError(
                f"no API key for {self.provider}: set {ENV_KEYS[self.provider]} "
                "(or pass a key in the website; it stays in your browser)"
            )
        url = PROVIDERS[self.provider]
        if self.provider == "anthropic":
            headers = {
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
            }
            payload = {
                "model": self.model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "system": system,
                "messages": [{"role": "user", "content": user}],
            }
        else:
            headers = {"Authorization": f"Bearer {self.api_key}"}
            if self.provider == "openrouter":
                headers["X-Title"] = "AI-Humanizer"
            payload = {
                "model": self.model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            }
        self.calls_made += 1
        data = self.transport(url, headers, payload)
        try:
            if self.provider == "anthropic":
                parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
                text = "".join(parts).strip()
            else:
                text = data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError(f"unexpected provider response shape: {str(data)[:300]}") from e
        if not text:
            raise LLMError("provider returned empty text")
        return text
