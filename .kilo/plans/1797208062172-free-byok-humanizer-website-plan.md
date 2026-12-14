# Free BYOK Humanizer + Website — Implementation Plan

## Goal

Make the existing Humanizer sketch actually rewrite text with an LLM, validate it honestly, and ship a free static website other people can use. Owner is user #1 (personal use via the Claude skill / own key); the website is for sharing with everyone else.

## Locked decisions (do not re-litigate during implementation)

1. **Positioning:** Writing-quality tool. No "bypasses all detectors" claim, no pass guarantee for any detector. Public results are a dated benchmark: named check, date, model, prompt version, raw before/after scores. This overrides the bypass wording in `wiki/decisions/2026-12-08-kickoff.md`; update that file to match.
2. **Rewrite engine:** Real LLM calls using the rules in `skills/humanizer/SKILL.md`. Regex code is scoring/fallback only, never the rewriter.
3. **Who pays:** BYOK (bring your own key). No operator-funded public endpoint. Website hosting must cost the owner $0.
4. **Providers (v1):** OpenRouter + OpenAI + Anthropic, called directly from the browser. OpenRouter free models are the $0 path for visitors without budget.
5. **Detector benchmark (v1):** Free/manual only. No paid detector APIs. Turnitin excluded (no public API) and stated as excluded.
6. **Quality loop per text:** 1 rewrite call → measure/audit scoring → at most 1 targeted repair call (2 calls total) → faithfulness gate. No unlimited repair rounds.
7. **Website:** Backend-free static site, JS port of measure/audit driven by a shared config, free-tier hosting on a free subdomain. No accounts, no analytics, no server-side storage of user text or keys.
8. **Genres (v1):** Existing eval genres (email, essay, social, academic, blog, creative). UI exposes only the general/academic measure modes that already exist; other genres map onto them.

## Current-state facts the implementation must fix

- `skills/humanizer/SKILL.md` is instructions for a host LLM, not runnable software. Nothing currently powers a website.
- `scripts/humanize.py:536-606` injects random filler (“a tear in the textual cloth”, repeated “and this is true and that is the case…”) via `vary_sentence_complexity`. This fabricates content, violates the no-invention rule in `CLAUDE.md`, and must be removed, not tuned.
- `scripts/humanize.py:702,718` strips all non-ASCII, silently destroying accents, smart quotes, and non-English text. Remove.
- `evals/detector_results.json` is empty for all 30 texts: no detector has ever been run. There is no baseline.
- `scripts/test_detectors.py` has six detector adapters with unverified endpoints. Do not trust or build on them for v1 (see Phase 3).
- `.env` is missing from `.gitignore`. A committed key is a live risk.
- The heuristic word-list “perplexity” in `measure.py`/`humanize.py` is not real model perplexity. Label it as a heuristic or replace it (Phase 3); never present it as GPTZero-style perplexity.

## Phase 0 — Safety and cleanup (before any new feature)

1. Add `.env`, `*.key`, and local key-disclosure files to `.gitignore`. Verify with `git status` that no secret file is tracked. Add a pre-commit note in README: keys live in `.env` locally or in the visitor's browser only.
2. Delete `vary_sentence_complexity` filler injection and the `random` import from `scripts/humanize.py`. `humanize()` must never add sentences, clauses, or words that were not in the input or in a model rewrite. Keep pure deletions/substitutions only as a clearly-labelled light-edit fallback for <150-word texts.
3. Remove ASCII-stripping in `scripts/humanize.py` CLI (keep UTF-8 end to end; fix any Windows console encoding at the print layer only).
4. Archive the old regex outputs under `evals/outputs/` with a note that they were superseded (do not silently overwrite history needed for before/after comparison).

## Phase 1 — Shared config

1. Extract every threshold, word list, and genre override from `skills/humanizer/scripts/measure.py` (198 lines) and `audit.py` (132 lines) into `skills/humanizer/config/thresholds.json` and `config/vocab.json`.
2. Make the Python scripts load the config (stdlib `json` only, no new dependencies). Keep CLI flags and exit codes unchanged.
3. Add golden-fixture tests: existing `tests/fixtures/` plus every `evals/inputs/*` file, asserting exact measure verdicts and audit flag counts. `python -m pytest -q tests` must stay green.

## Phase 2 — LLM rewrite core (the actual engine)

1. Distil `SKILL.md` into a versioned prompt template (`skills/humanizer/prompts/rewrite-v1.md`): no-invention rule, preserve numbers/names/quotes, genre instructions for general vs academic, light-edit path under 150 words. SKILL.md and the prompt must not diverge: generate one from the other or test that both contain the locked rules.
2. Build a provider-agnostic client in Python (`scripts/llm_client.py`): OpenRouter, OpenAI, Anthropic adapters behind one `rewrite(text, genre, model) -> str` interface. Keys from environment only. Surface provider errors verbatim-ish (invalid key, rate limit, context length) instead of stack traces.
3. Rewire `scripts/humanize.py` to: measure input → LLM rewrite → measure/audit output → faithfulness check → at most one repair call quoting the specific failed checks → final measure/audit. Remove `fix_measure_failure`/`force_short_sentences`-style structural hacks; length problems are fixed by the repair prompt, not by mechanical splitting.
4. Faithfulness gate (mechanical, in Python and later in JS):
   - Every number (including decimals, %, years) in the input appears in the output.
   - Every quoted span in the input appears verbatim or fails the gate.
   - Capitalized proper-name tokens from the input are preserved (allow possessive/plural variation).
   - Output word count within 60–140% of input for rebuild mode.
   - On gate failure: return the better of rewrite/repair by combined score, with an explicit warning field. Never silently ship altered facts.
5. Text limits for v1: single request up to 3,000 words. Above that, the CLI and site instruct the user to split by section. No chunking pipeline in v1.
6. Determinism note: model output varies. Set temperature low (0.3–0.7 per provider norm), record model + prompt version + date in every eval output file so results are reproducible enough to interpret.

## Phase 3 — Honest validation (free only)

1. **Local detector gate first:** Pick one reproducible open detector runnable on CPU (evaluate Binoculars vs Fast-DetectGPT on the controls in step 2; choose the one that separates controls cleanly at feasible size/speed; pin model and library versions). It is a regression gate, not a public claim about commercial detectors. Add it as an optional-dependency script (`scripts/local_detector.py`), excluded from default CI if heavy.
2. **Controls before claims:** Run the local detector on (a) raw `evals/inputs/*`, (b) the human control `tests/fixtures/rebuilt_automation.txt`, (c) Phase 2 outputs. If it cannot separate (a) from (b), say so and do not use it as a gate.
3. **Manual free web checks:** Small subset only (e.g. 6 texts: 1 per genre, raw vs humanized = 12 checks). Manual use of free detector websites, respecting their terms (no scraping/automation). Record detector name, date, score/verdict, and model used in `evals/benchmark-v1.md`. Turnitin listed as "not tested, no public API".
4. **Regenerate eval outputs** with the Phase 2 engine: `evals/inputs/*` → `evals/outputs/*` → measure/audit JSON in `evals/scores/`. Owner does a blind naturalness read (1–5) on shuffled raw/humanized pairs; record scores per genre.
5. **Release gates for v1 (aggregate, reported per genre):**
   - measure.py pass rate on humanized outputs materially above raw baseline (report both numbers; no fixed magic target until baseline exists).
   - audit flags reduced vs raw on every genre.
   - Faithfulness gate passes on ≥95% of outputs; every failure disclosed in benchmark notes.
   - Owner blind naturalness ≥4.0/5 average for humanized outputs.
   - Local detector scores shift toward the human control (report distributions, not just pass/fail).
   - All pytest tests and parity tests green.
6. Publish `evals/benchmark-v1.md` with the dated caveats from Locked Decision 1. Re-running it monthly is optional owner homework, not automated.

## Phase 4 — Website (static, $0 to operate)

1. New `web/` directory: plain HTML/CSS/JS (no framework, no build step beyond copying static files). Deploy target: Cloudflare Pages or GitHub Pages on the free subdomain (`*.pages.dev` / `*.github.io`). No custom domain in v1 (that costs money).
2. Page features:
   - Textarea input with live word count and the 3,000-word limit enforced with a clear message.
   - Genre toggle: General / Academic only.
   - Provider select (OpenRouter / OpenAI / Anthropic), model text field with sensible defaults, API key password field. Key stored only in `localStorage`; a "Forget key" button; plain warning that the key stays in this browser and text goes only to the chosen provider.
   - Pre-flight notice: "This sends your text to {provider} with your key. Up to 2 API calls (rewrite + possible repair), charged to your key." Button disabled until provider, model, and key are present.
   - Output pane: rewritten text, copy + download (.txt) buttons, before/after measure scores, audit flags list, faithfulness warnings, and a "scores are heuristic, not a detector guarantee" line.
   - Progress state across the ≤2 calls; provider error messages shown inline; no retries that silently spend the user's money.
3. JS port of measure/audit reading the same `config/*.json` from Phase 1. Parity gate: run both Python and JS over all fixtures + eval inputs in CI and require identical verdicts and flag counts. If parity breaks, CI fails; the port does not ship diverging.
4. Faithfulness gate ported to JS with the same rules as Phase 2.4. Corrections to gate behavior must land in both implementations plus parity tests in the same change.
5. Security/privacy basics: strict Content-Security-Policy, no third-party scripts, no analytics, no cookies, keys never logged, never put in URLs. Document the shared-computer risk of `localStorage` keys in the FAQ text on the page.
6. Accessibility floor: labelled controls, keyboard operable, works with JS-blocked showing an explanation (the site needs JS for BYOK calls; say so).

## Phase 5 — Open-source publication

1. README: what it does, the writing-quality positioning, install for Claude Code and claude.ai (`.skill` zip), website use with BYOK instructions, limits and honesty section (from `SKILL.md` "Limits"), dated benchmark link, attribution (Wikipedia CC BY-SA 4.0, Herbold et al. 2023, Brown Corpus).
2. LICENSE: MIT (per `wiki/phase-2-claude-ai-skill.md`; owner confirms at publication, it is the only open question deliberately left to that moment).
3. CHANGELOG.md, CONTRIBUTING noting the parity rule (Python/JS changes land together) and the no-fabrication rule.
4. CI (GitHub Actions, free for public repos): pytest + JS parity tests + website smoke check that key fields never render into outgoing URLs/logs in tests.
5. Package `humanizer.skill` from `skills/humanizer/` and attach to the first GitHub release with the benchmark version named in the release notes.

## Out of scope for v1 (explicit)

- Any "bypass/guaranteed undetected" claim; Turnitin or paid commercial detector automation.
- Operator-funded hosted inference, accounts, usage tracking, payments/donations plumbing.
- Voice profiles, intensity selector beyond light/standard implied by length, output-format options (plain text only).
- Chunking long documents, file upload formats beyond .txt paste/download, non-English optimization (UTF-8 must not corrupt text, but thresholds are English-only).
- Custom domain, mobile app, browser extension.

## Risks and mitigations

- **JS/Python parity drift** → shared config + CI golden parity tests (Phases 1, 4.3).
- **BYOK friction / secret leakage** → password field, localStorage-only, forget button, `.gitignore` fix, no logging; OpenRouter free models as the $0 on-ramp.
- **Meaning drift from LLM rewrite** → faithfulness gate + owner blind reads; failures disclosed, never silently shipped.
- **Detector drift** → dated benchmark only; local detector is a regression gate, commercial claims stay scoped to the manual subset and its date.
- **Cost creep for the owner** → $0 design enforced: static free hosting, no backend, no paid APIs, no custom domain, CI on free public-repo minutes.

## Validation checklist (implementation is done when all are true)

- [ ] `python -m pytest -q tests` green, including new config and faithfulness tests.
- [ ] No filler-injection code remains; grep for the removed phrases returns nothing in `scripts/`.
- [ ] Phase 2 CLI rewrites a sample via each of the three providers (owner's own keys) and via the skill path, with identical locked rules.
- [ ] `evals/benchmark-v1.md` exists with raw vs humanized measure/audit, local detector distributions, manual-check table, blind naturalness scores, and caveats.
- [ ] Website loads from the free subdomain, completes a rewrite with an OpenRouter free model key, shows scores/warnings, and stores nothing server-side (verified: no backend exists to store anything).
- [ ] JS/Python parity CI passes on all fixtures and eval inputs.
- [ ] README/LICENSE/CHANGELOG present; no page, doc, or commit in the repo promises detector bypass.
