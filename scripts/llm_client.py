#!/usr/bin/env python3
"""Provider-agnostic BYOK LLM client (stdlib only).

Providers: openrouter, openai, anthropic, google (Gemini free tier),
groq (free tier). Keys come from the caller (env vars in the CLI,
browser localStorage in the website JS port).
The transport is injectable so tests never touch the network.
"""
import json
import urllib.error
import urllib.request

PROVIDERS = {
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "openai": "https://api.openai.com/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "google": "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
}
ENV_KEYS = {
    "openrouter": "OPENROUTER_API_KEY",
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "groq": "GROQ_API_KEY",
    "google": "GOOGLE_API_KEY",
}
ENV_ALIASES = {"google": ["GEMINI_API_KEY"]}
DEFAULT_MODELS = {
    "openrouter": "openai/gpt-4o-mini",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-haiku-latest",
    "groq": "llama-3.3-70b-versatile",
    "google": "gemini-2.5-flash",
}


def resolve_api_key(provider, environ):
    """Provider key from an environ mapping, including aliases (Gemini)."""
    primary = ENV_KEYS.get(provider)
    if primary and environ.get(primary):
        return environ[primary]
    for alias in ENV_ALIASES.get(provider, []):
        if environ.get(alias):
            return environ[alias]
    return None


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

    def _rewrite_once(self, system, user, max_tokens=4096, temperature=0.5):
        if not self.api_key:
            raise LLMError(
                f"no API key for {self.provider}: set {ENV_KEYS[self.provider]} "
                "(or pass a key in the website; it stays in your browser)"
            )
        url = PROVIDERS[self.provider]
        if self.provider == "google":
            url = url.format(model=self.model)
            headers = {"x-goog-api-key": self.api_key}
            payload = {
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"parts": [{"text": user}]}],
                "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
            }
        elif self.provider == "anthropic":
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
        detail = ""
        try:
            if self.provider == "google":
                cand = (data.get("candidates") or [{}])[0]
                parts = ((cand.get("content") or {}).get("parts") or [])
                text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                if not text and cand.get("finishReason"):
                    fr = cand["finishReason"]
                    mapped = "length" if fr == "MAX_TOKENS" else fr
                    detail = f" (finish_reason={mapped})"
            elif self.provider == "anthropic":
                parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
                text = "".join(parts).strip()
                if not text and data.get("stop_reason"):
                    detail = f" (finish_reason={data['stop_reason']})"
            else:
                choice = data["choices"][0]
                msg = choice.get("message") or {}
                content = msg.get("content")
                if isinstance(content, list):  # some providers return content parts
                    content = "".join(
                        p.get("text", "") if isinstance(p, dict) else str(p) for p in content
                    )
                text = (content or "").strip() if isinstance(content, str) else ""
                if not text:
                    bits = []
                    if choice.get("finish_reason"):
                        bits.append(f"finish_reason={choice['finish_reason']}")
                    if msg.get("reasoning"):
                        bits.append("model returned reasoning but no final text (reasoning model spent the token budget)")
                    if msg.get("refusal"):
                        bits.append(f"refusal: {msg['refusal']}")
                    detail = (" (" + "; ".join(bits) + ")") if bits else ""
        except (KeyError, IndexError, TypeError) as e:
            raise LLMError(f"unexpected provider response shape: {str(data)[:300]}") from e
        return text, detail

    def rewrite(self, system, user, max_tokens=4096, temperature=0.5):
        """Rewrite with one automatic retry when a reasoning model spends the
        token budget on reasoning and returns no final text. The retry doubles
        max_tokens (capped). calls_made counts every provider call honestly.
        """
        cap = 8192 if self.provider == "anthropic" else 16384
        budget = min(max_tokens, cap)
        text, detail = self._rewrite_once(system, user, max_tokens=budget, temperature=temperature)
        if text:
            return text
        retryable = "finish_reason=length" in detail or "reasoning" in detail
        if retryable and budget < cap:
            text, detail = self._rewrite_once(
                system, user, max_tokens=min(cap, budget * 2), temperature=temperature
            )
            if text:
                return text
        raise LLMError(
            f"provider returned empty text{detail}. Try another model, ideally a non-reasoning chat model."
        )
