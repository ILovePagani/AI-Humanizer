# Changelog

## Unreleased

- Real LLM rewrite engine with BYOK providers (OpenRouter, OpenAI, Anthropic), replacing the regex transformer that injected filler text. Mechanical code now only scores and selects between model attempts.
- Faithfulness gate: numbers, names, and quoted spans must survive a rewrite, with a visible warning when they do not.
- At most one repair call per text (two API calls total), replacing unlimited mechanical fix loops.
- Shared scoring config in `skills/humanizer/config/` (JSON), consumed by Python and by the website JavaScript port, with CI parity tests.
- Static BYOK website in `web/` with no backend, no accounts, and no analytics. Deployable free on Cloudflare Pages or GitHub Pages.
- `.env` and key files added to `.gitignore`.
- Benchmark protocol in `evals/benchmark-v1.md` (dated, manual free-detector subset plus a local open detector gate; Turnitin excluded, no public API). Results not yet filled in.
- Phase 6 experiment harness (`scripts/local_detector.py`, `scripts/detector_experiment.py`): sentence-level local detector scoring, targeted repair from flagged sentences, and gates-first candidate selection for offline experiments. A GPT-2 ONNX baseline was measured (63 texts, `evals/phase6/baseline.jsonl`): the perplexity proxy failed to separate the human control from raw AI inputs, so candidate generation stays blocked on a BYOK key, no prompt rules were promoted, and no detector scores are claimed for the product.
- Phase 7 strength levels (Light/Standard/Deep) with best-of-3 candidate selection under a hard cap of 5 provider calls per text, paragraph-boundary chunking above 1,000 words, a flagged-sentence rewrite mode fed by the user's own detector results, prompt v2, and a manual benchmark protocol (one named detector, 300+ word texts, median under 30% AI as the phase bar, no per-text guarantee).
- Phase 8 tooling: owner round recorder (`scripts/record_round.py`, per-detector medians in `evals/rounds.jsonl`), interim 300+ word probe essay, and experimental prompt v3 draft (sentence-opener diversity, CLI `--prompt-version rewrite-v3` only, not a default). GPTZero is the primary tuning detector; free models only, including for tests. Grubby.ai research recorded as closed-source with no reusable technique.
- Google Gemini and Groq BYOK providers in the CLI and website (both have free tiers with separate quotas from OpenRouter), so hitting one provider's daily free limit no longer blocks rewriting.
