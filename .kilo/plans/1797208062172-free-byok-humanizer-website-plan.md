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

## Phase 6 addendum (2026-12-14): detector-score optimization

Locked decisions for this phase:

1. **Target:** local open detector (Binoculars/Fast-DetectGPT family) inside the offline loop, plus a small dated manual subset on free detector websites. Claims cover only named, dated checks actually run. No undetectable guarantee, no "bypasses all detectors" copy anywhere.
2. **Where optimization runs:** CLI/eval experiments offline with the owner's key. Website stays at the existing 2-call cap and gains only prompt rules learned from experiments. No detector model in the browser.
3. **Tradeoff rule:** gates first. Faithfulness pass and naturalness (owner blind/read-aloud, 4/5 average bar on the experiment subset) are vetoes. Among candidates passing all gates, lowest local detector score wins. Filler injection and random synonym swaps stay banned even if they move scores.

Ordered tasks:

1. **Baseline before any tuning.** Run the current pipeline on all 30 `evals/inputs/*` outputs (owner key). Score raw inputs, current humanized outputs, and the human control `tests/fixtures/rebuilt_automation.txt` with (a) measure/audit (existing), (b) each candidate local detector. Pick the local detector that cleanly separates human control from raw AI at feasible CPU cost; pin library/model versions in `scripts/local_detector.py`. If neither separates the controls, stop and report that instead of faking a gate.
2. **Sentence-level diagnosis.** Extend the chosen local detector run to per-sentence scores for raw vs humanized texts. Record which sentences carry the AI signal (low-variance perplexity runs, generic constructions) in `evals/gap-analysis.md` update. This is the evidence the repair prompt will use; no blind prompt tweaking before this step.
3. **Detector-informed repair experiment (CLI only).** Candidate generation per text: current rewrite, plus targeted repair prompts that rewrite only the flagged sentences (restructure around the same facts, vary clause structure and word choice, keep every number/name/quote). Also test best-of-N (N=3) full rewrites with varied instruction emphasis. All candidates scored by: faithfulness gate, measure/audit, local detector (whole-text and worst-sentence), owner blind naturalness on a shuffled subset.
4. **Selection rule implementation.** In the CLI experiment harness only, implement the gates-first selection rule above as a pure function with unit tests (faithfulness fail excludes regardless of detector score; naturalness floor is a manual field in eval records, not automated). Website/CLI production path keeps the existing 2-call loop unchanged until step 5 promotes learned rules.
5. **Promote learnings into the shared prompt.** Distil only the rules that measurably lowered local detector scores while passing gates into `skills/humanizer/prompts/rewrite-v1.md` (bump to rewrite-v2) and the mirrored website system prompt. Re-run the 30-text eval with the 2-call production loop. Confirm measure/audit/faithfulness do not regress and blind naturalness holds.
6. **Manual subset benchmark.** Owner manually checks raw vs new humanized output for 6 texts (1 per genre) on free detector website tiers, respecting their terms (no automation). Record detector name, date, score/verdict in `evals/benchmark-v1.md`. Turnitin stays explicitly excluded.
7. **Publish dated results.** Fill `evals/benchmark-v1.md`: local detector distributions raw vs humanized vs human control, measure/audit deltas, faithfulness failures disclosed, blind naturalness, manual subset table, and caveats (local detector is a proxy, commercial detectors differ and drift). Update README benchmark summary to match only what was actually measured.

Phase 6 validation checklist:

- [ ] Local detector choice justified by control separation data recorded in the benchmark file.
- [ ] At least the 30-text eval re-run with before/after local detector distributions; improvement claimed only if distributions actually shifted toward the human control.
- [ ] Every promoted prompt rule traces to an experiment where it lowered detector score without breaking faithfulness or naturalness gates.
- [ ] Website still completes a real rewrite within 2 calls; parity and pytest suites green.
- [ ] No copy anywhere promises undetectability; benchmark states dates, detector identities, and exclusions.

## Phase 7 addendum (2026-12-14, later): trusted-tool architecture, adapted to $0 BYOK

Research basis (established tools only: Undetectable.ai, StealthGPT, WriteHuman, Walter Writes AI):

- All four use purpose-built fine-tuned models trained on human writing with detector feedback. Not replicable at $0; our equivalent is a strong BYOK frontier model plus corpus-derived structural rules (existing measure profile).
- All four do structural rewrites (clause order, sentence rhythm/burstiness, paragraph structure), never synonym spinning. Matches our prompt direction.
- All four expose strength levels tied to a readability/purpose setting (Undetectable Quality/Balanced/More Human + High School..Doctorate; Walter Simple/Standard/Enhanced + Academic mode; StealthGPT Lite/Standard/Super). Intended workflow: start light, escalate if score stays high.
- Detector feedback separates leaders: Undetectable's detector layers inform rewriting, WriteHuman Premium generates 3 scored variations and delivers the best, Walter auto-scans after rewriting, StealthGPT ships a built-in detector for verify/retry. Meaning drift is the known failure mode at high strength (independent tests caught Undetectable dropping numbers/citations); our faithfulness gate is the guard.
- Independent six-detector benchmarks disagree monthly and several benchmark operators are vendors (HumanizerBench is WriteHuman's, HumanizerEval is StealthGPT's). Best mean pass rates run about 70-84% depending on panel/detector; Pangram and Originality.ai 5.0 are hardest; academic essays are the hardest category; no tool reliably clears every detector. Never copy marketing percentages into our claims.
- Chunking matters: Walter recommends sections under 1,000 words. Our single 3,000-word pass is weaker per section.

Locked decisions for this phase:

1. **Architecture:** best-of-3 candidates selected by existing gates (faithfulness veto, then measure pass rate, then fewest audit flags), exposed as strength levels. Manual flagged-sentence repair mode fed by the owner's own detector runs. This supersedes the Phase 2/6 two-call cap for the website; CLI keeps its current loop plus the same selection logic.
2. **Free constraint:** $0 operator cost always (static hosting, BYOK). Visitors pay only via their own key, with a $0 path through free models. Hard cap of 5 provider calls per text on the website including empty-reply retries; the UI states the cap before running and shows the exact count used. When the cap is hit, return the best candidate so far instead of spending more.
3. **Strength levels:** Light = light-edit prompt, 1 candidate. Standard = rewrite-v1 rules plus the length-preservation rule, best-of-3 with varied instruction emphasis (structure, word choice, rhythm). Deep = best-of-3 with aggressive structural rebuild instructions, then one targeted repair pass on the selected candidate using its specific failed measure checks and audit categories. Default is Standard. Empty-reply retries count toward the cap.
4. **Chunking:** texts over 1,000 words are split at paragraph boundaries into chunks of at most 1,000 words. Multi-chunk texts use single-candidate Light/Standard treatment per chunk (no best-of-3) so the 5-call cap stays meaningful; single-chunk texts get the full strength treatment. Chunk boundaries never split a paragraph.
5. **Manual flagged-sentence mode:** user can paste sentences their detector flagged (one per line). The tool rewrites only those sentences in place, keeps the rest of the text word-for-word, preserves every number/name/quote, and runs the same gates. This is the manual equivalent of the trusted tools' detector loop; no detector integration is built.
6. **Success metric:** under 30% AI likelihood on ONE named detector (owner names it in `evals/benchmark-v1.md` before validation runs; detector + version/date recorded per run), texts of 300+ words, at least 10 essays, median and range reported, before/after pairs. No per-text guarantee in any copy. Academic genre is expected to be hardest; report it separately, do not average it away.
7. **Tradeoff rule (unchanged from Phase 6):** faithfulness and naturalness are vetoes. Detector percentage never overrides a gate. Filler injection and random synonym swaps stay banned. Strength escalation is user-controlled and each level's prompt must say what it changes.

Ordered tasks:

1. **Prompt v2.** Create `skills/humanizer/prompts/rewrite-v2.md` from v1 plus: strength-level instruction blocks (Light/Standard/Deep), chunk-local rewrite rules (each chunk must stand alone, no cross-chunk references invented), and an explicit high-perplexity word-choice rule (prefer the specific, less predictable natural word over the generic first choice; never thesaurus-forced). Keep the no-invention, length 85-115%, and faithfulness rules verbatim. Bump prompt version string in CLI and website.
2. **Candidate generation + selection (shared logic).** In Python (`scripts/humanize.py`): generate N candidates per strength level, reuse `_score_candidate` tuple ordering generalized gates-first (faithfulness, then measure rate, then audit count), enforce the call cap by counting `client.calls_made` deltas including internal retries. In `web/app.js`: mirror the same generation prompts, selection tuple, and cap counter. Show all candidates? No: deliver the selected one plus its scores; list alternates collapsed with per-candidate scores so the user can see why.
3. **Strength UI.** Replace the General/Academic-only control with Purpose (General/Academic, existing measure genre) × Strength (Light/Standard/Deep). Show expected call count per combination before running ("Standard on 800 words: 3 calls"). Multi-chunk warning text when over 1,000 words.
4. **Chunking.** Implement paragraph-boundary splitting in Python and JS (shared rules, parity-tested on fixtures: no chunk over 1,000 words unless a single paragraph exceeds it, chunks rejoined in order). Per-chunk treatment per Locked Decision 4. Faithfulness and measure/audit run on the reassembled full text as well as per chunk.
5. **Flagged-sentence mode.** Add a mode toggle: "Rewrite flagged sentences only". Inputs: full text + flagged sentences textarea. Matcher tolerant to whitespace/punctuation differences (normalize; unmatched flagged lines are reported, not silently ignored). Output paragraph keeps unflagged sentences verbatim. Gates run on the full reassembled text.
6. **Manual validation loop with owner.** Owner runs at least 10 essays of 300+ words (mixed genres, academic reported separately): records original vs humanized AI% on the named detector. For any text still at or over 30% AI, owner pastes the detector's flagged sentences into flagged mode and re-tests. Record every round in `evals/benchmark-v1.md` (detector, version if shown, date, model, strength, word count, before/after %). Success for the phase: median under 30% AI across the set with faithfulness failures disclosed and owner naturalness at least 4/5 average. If median misses 30%, tune prompt v2 rules (one change at a time, re-run the same 10 texts) before adding machinery.
7. **Docs and claims.** Update README benchmark summary only from measured Phase 7 rounds. No under-30% promise in UI copy; the 30% figure appears only as a dated benchmark result with detector named.

Phase 7 validation checklist:

- [ ] Strength levels work in CLI and website with identical selection outcomes on shared fixtures (parity where applicable).
- [ ] Call cap enforced: no run exceeds 5 provider calls including retries; counter shown matches actual `calls_made`.
- [ ] Chunking parity tests pass; no chunk splits a paragraph; reassembled output preserves paragraph order.
- [ ] Flagged mode leaves unflagged sentences byte-identical in tests (whitespace-normalized comparison).
- [ ] `evals/benchmark-v1.md` holds at least 10 before/after detector pairs (300+ words) with detector named and dated; median and range computed from the recorded numbers, not estimated.
- [ ] pytest and JS parity suites green; no copy promises a score.

## Phase 8 addendum (2026-12-14, later): Grubby findings, GPTZero-primary tuning, free models only

Grubby.ai research finding: **not open source**. It is a closed commercial SaaS (Next.js/Supabase/Stripe, OpenAI with Azure failover; the lead developer's portfolio describes a proprietary rewrite pipeline). There is no code to reuse, fork, or learn from beyond public descriptions. Its public method is strength levels (Subtle/Natural/Heavy), sentence-level length variation and word swaps, conversational tone, and modes named after the target detector. Independent tests (GPTZero's own review, Originality.ai's review, HumanizerEval Nov 2026) found its output still flagged at or near 100% AI by GPTZero, Originality.ai, Winston AI, and Copyleaks, while passing ZeroGPT, QuillBot, and Writer; one strict five-detector benchmark put its weighted bypass at 10.4%. Its "ChatGPT watermark removal" claim is marketing language with no documented mechanism. Conclusion: no secret technique exists to import. Our Phase 7 architecture (strength levels, best-of-3, flagged repair, faithfulness gate) already covers Grubby's described method. Do not spend implementation time on Grubby clones or "watermark" features.

Measured owner data so far (see `evals/benchmark-v1.md`): QuillBot v7.1.0 scored one 190-word humanized essay at 7% AI, while a second humanized essay scored 100% AI on both GPTZero and Grammarly. Detector choice dominates the result. QuillBot is lenient; GPTZero is the strict, informative signal.

Locked decisions for this phase:

1. **Primary detector: GPTZero** for all tuning measurements. QuillBot is a secondary sanity check only and its percentages are never averaged with GPTZero's. Grammarly results are recorded when available but do not drive tuning.
2. **Free models only, no exceptions.** No paid model is used for the product or for comparison tests, even once. All results are free-model results and must be labeled as such. Model ceiling is accepted and measured, not assumed away.
3. **Next scan spend:** flagged-mode loop on the essay that scored 100% on GPTZero, before any new prompt work or model comparison.
4. **Tradeoff rule unchanged:** faithfulness and naturalness vetoes outrank detector percentages. No filler injection, no random synonym swaps, no hidden characters or whitespace tricks (detectors and Turnitin-class systems flag those, and they break trust in the tool).

Ordered tasks:

1. **Flagged-loop experiment on the known GPTZero failure (owner-run, one rescan).** Owner copies GPTZero's highlighted sentences from the 100%-AI essay, runs flagged mode in the website (full text plus flagged lines), rescans the output on GPTZero, and records: word count, free model used, strength (flagged mode uses Standard prompt plus flagged rules), GPTZero % before and after, and whether unflagged sentences survived per the tool's own preservation check. Record as benchmark round 3.
2. **Decision gate from task 1.**
   - If GPTZero drops materially (20 points or more): targeted repair works. Next tune the flagged prompt (sentence-level restructure instructions) and repeat on a fresh essay.
   - If GPTZero barely moves (under 10 points): sentence-level repair of a full rewrite is not enough against GPTZero's perplexity/burstiness signals. Move to task 4 (prompt v3 structural rules) before more flagged experiments.
   - Between 10 and 20 points: repeat flagged loop once on a second essay before deciding; single-text results swing widely.
3. **Free-model comparison (owner-run, 2-3 GPTZero scans).** Same fixed probe essay (300+ words, not used for prompt writing), Deep strength, through 2-3 free OpenRouter models the owner chooses from the current free list. Record GPTZero % per model. Pick the best free model as the documented recommended default in README and as the website's prefilled OpenRouter free suggestion if the owner approves the pick. No paid lanes.
4. **Prompt v3, evidence-led only.** Change one rule family per round, retest on the fixed probe essay plus one fresh essay, keep the change only if GPTZero improves without breaking faithfulness or the naturalness floor. Candidate rule families, in order: (a) sentence-opener diversity (no repeated subject-first openings across consecutive sentences), (b) paragraph template breaking (vary where the point lands in a paragraph; ban topic-sentence plus three supports plus wrap-up rhythm), (c) clause-structure mixing (subordinate openers, parentheticals, and plain declaratives rotated by content need, not decoration). Each rule lands in `rewrite-v3.md` and the website prompt together, version bumped, with the round recorded in the benchmark.
5. **Accumulate clean pairs.** Continue owner manual rounds until at least 10 GPTZero rows exist at 300+ words with originals scored, academic reported separately, median and range published. QuillBot rows stay in a separate secondary table.
6. **Claims discipline.** README and UI copy may cite only recorded GPTZero medians/ranges with date, free-model caveat, and word counts. The 30% bar is reported as met or missed from data, never promised per text.

Phase 8 validation checklist:

- [ ] Benchmark holds the Grubby conclusion (closed source, no reuse) so future sessions do not re-research it.
- [ ] Round 3 flagged-loop result recorded with before/after GPTZero % on the same essay.
- [ ] Decision gate outcome recorded with the point movement that triggered it.
- [ ] Free-model comparison recorded per model; recommended free default named in README matches the winning row.
- [ ] Any prompt v3 rule traces to a round where it moved GPTZero without breaking faithfulness/naturalness gates; no rule ships on intuition alone.
- [ ] At least 10 GPTZero before/after rows at 300+ words, or an explicit recorded statement that manual scan quota stopped the set short, with the partial median/range shown.
- [ ] No paid model was used anywhere in the phase; no copy promises a detector score.

## Phase 9 addendum (2026-12-14, later): GPTZero flagged-loop gate

Measured state: round 1 QuillBot 7% AI at 190 words (preliminary, lenient detector). Round 2 scored 100% AI on GPTZero and Grammarly. Latest owner report: another full rewrite with no flagged loop yet also scored 100% AI on GPTZero (model/strength/words not provided; recorded as round 2b with known fields only). No flagged-mode result exists yet; the Phase 8 gate is untested.

Locked: GPTZero primary; free models only including tests; work lands on Tinkering (Web-UI stays clean off master for later UI work; any session starts with `git checkout Tinkering` and a green pytest run); faithfulness/naturalness vetoes outrank detector percentages; no filler, synonym spinning, or whitespace tricks.

Ordered tasks:

1. Owner flagged-loop experiment (round 3) on Tinkering code: serve `web/`, hard-refresh, use the 100%-GPTZero essay, copy GPTZero highlighted sentences exactly, website Rewrite mode = "Flagged sentences only", verify no faithfulness warning and unflagged sentences unchanged, rescan once on GPTZero, record via `scripts/record_round.py add --detector GPTZero --strength flagged --original-pct 100 --flagged-pct <rescan> ...`. Record round 2b similarly once owner confirms its model/strength/words.
2. Decision gate on round 3 drop from 100: 20+ points means targeted repair works, tune flagged prompt next and repeat on a fresh 300+ word essay. Under 10 points means sentence repair insufficient, skip to task 3. 10-19 points means repeat once on a second essay before deciding. The gate is implemented as `record_round.py gate` so the verdict is computed, not eyeballed.
3. Prompt v3 A/B only per gate outcome: fixed probe essay at Deep, v2 vs v3 (CLI `--prompt-version rewrite-v3`), same free model, GPTZero scan each, both recorded. Promote v3 to website + CLI default only if it wins without faithfulness failure or naturalness below 4/5. Next rule families in order: paragraph-template breaking, clause-structure mixing.
4. Free-model comparison after tasks 1-3, scan quota permitting: same probe, Deep, v2, 2-3 owner-chosen free OpenRouter models, one GPTZero scan each, recorded. Winner becomes documented recommended free default. No paid lane.
5. Accumulate at least 10 GPTZero rows at 300+ words with originals scored (academic separate) via record_round summary medians, or record explicitly that scan quota stopped the set short with partial median/range.

Validation: pytest green on Tinkering (42 tests at Phase 9 start); round 3 in `evals/rounds.jsonl` via the recorder with same-essay before/after; gate outcome + point movement written into `evals/benchmark-v1.md`; any prompt promotion traces to a recorded round with gates green; no copy promises a detector score; free-model caveat on every published number.
