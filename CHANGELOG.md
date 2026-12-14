# Changelog

## Unreleased

- Real LLM rewrite engine with BYOK providers (OpenRouter, OpenAI, Anthropic), replacing the regex transformer that injected filler text. Mechanical code now only scores and selects between model attempts.
- Faithfulness gate: numbers, names, and quoted spans must survive a rewrite, with a visible warning when they do not.
- At most one repair call per text (two API calls total), replacing unlimited mechanical fix loops.
- Shared scoring config in `skills/humanizer/config/` (JSON), consumed by Python and by the website JavaScript port, with CI parity tests.
- Static BYOK website in `web/` with no backend, no accounts, and no analytics. Deployable free on Cloudflare Pages or GitHub Pages.
- `.env` and key files added to `.gitignore`.
- Benchmark protocol in `evals/benchmark-v1.md` (dated, manual free-detector subset plus a local open detector gate; Turnitin excluded, no public API). Results not yet filled in.
