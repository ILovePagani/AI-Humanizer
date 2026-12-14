# Benchmark v1 — dated results

Status: NOT YET RUN. No numbers below are measured yet. Fill this in from an
actual run; do not copy numbers from other projects or detectors' marketing.

## What this benchmark is

- Writing-quality tool validation. Passing the human-writing profile does not
  guarantee any AI detector will pass the output, and no detector is promised.
- Detectors tested manually (free web tiers, small subset) are listed with
  date and score. Turnitin is NOT tested: it has no public API.
- The local open detector (`scripts/local_detector.py`) is a regression
  signal only, not a commercial detector.

## Run provenance (fill per run)

| Field | Value |
|---|---|
| Date | TBD |
| Provider + model (rewrite) | TBD |
| Prompt version | rewrite-v1 |
| measure.py / audit.py config | skills/humanizer/config (commit TBD) |

## Results to fill

| Genre | N | Raw measure pass | Humanized measure pass | Raw audit flags | Humanized audit flags | Faithfulness failures | Blind naturalness (1-5) |
|---|---|---|---|---|---|---|---|
| academic | 5 | TBD | TBD | TBD | TBD | TBD | TBD |
| blog | 5 | TBD | TBD | TBD | TBD | TBD | TBD |
| creative | 5 | TBD | TBD | TBD | TBD | TBD | TBD |
| email | 5 | TBD | TBD | TBD | TBD | TBD | TBD |
| essay | 5 | TBD | TBD | TBD | TBD | TBD | TBD |
| social | 5 | TBD | TBD | TBD | TBD | TBD | TBD |

Manual free-detector checks (subset, 1 text per genre, raw vs humanized):

| Detector | Date | Text | Raw verdict/score | Humanized verdict/score |
|---|---|---|---|---|
| TBD | TBD | TBD | TBD | TBD |

## Release gates (from plan)

- Humanized measure pass rate materially above raw baseline (report both).
- Audit flags reduced vs raw on every genre.
- Faithfulness failures at most 5% of outputs, each disclosed above.
- Owner blind naturalness at least 4.0/5 average on humanized outputs.
- Local detector distributions shift toward the human control
  (`tests/fixtures/rebuilt_automation.txt`), reported as distributions.
- `python -m pytest -q tests` green.

## Phase 6 status (2026-12-14, updated same day)

Harness implemented and a real baseline was measured with the ONNX GPT-2
adapter. Result: the GPT-2 perplexity proxy does NOT separate the human
control from raw AI inputs, so per the plan's stop rule it must not drive
candidate selection or prompt promotion. Nothing in the tables above has
been filled in, and no prompt rule was promoted.

What exists now:

- `scripts/local_detector.py`: pluggable local detectors (Binoculars if
  installed, else a GPT-2 sentence-perplexity adapter using transformers).
  Sentence-level scores included. The GPT-2 `ai_score` is a documented
  ranking proxy for experiments only, not a detector probability.
- `scripts/detector_experiment.py`: `baseline` scores raw inputs, existing
  outputs, and the human control to JSONL with worst sentences. `generate`
  (needs a BYOK key) builds a targeted repair from locally flagged
  sentences, optionally a third emphasis candidate, and selects with the
  locked gates-first rule (faithfulness and naturalness veto; lowest local
  detector score wins among passing candidates).

What was attempted and measured on 2026-12-14:

- Environment check: no OPENROUTER/OPENAI/ANTHROPIC key present; torch,
  transformers, and binoculars missing; onnxruntime, tokenizers, and numpy
  present. That made a quantized GPT-2 ONNX perplexity adapter feasible
  with no torch download (281 MB model cached under
  `evals/phase6/models/`, gitignored).
- First baseline attempt exposed a methodology bug: scoring sentences cold
  (no context) inflated perplexities into the hundreds and saturated the
  proxy at 0.0. Fixed to one contextual pass over the full text with
  per-token losses grouped by sentence via tokenizer offsets.
- Fixed baseline (`evals/phase6/baseline.jsonl`, 63 records: 31 raw inputs,
  31 existing superseded regex outputs, 1 human control):
  - Raw inputs: median whole-text mean perplexity 50.7 (range 18.9-97.9),
    median sentence-perplexity CV 1.76.
  - Existing regex outputs: median mean perplexity 67.7, median CV 3.00.
  - Human control (`rebuilt_automation.txt`, n=1): mean perplexity 33.3,
    CV 1.80.
  The control does not sit where the naive proxy expects (its perplexity
  is lower than the raw median and its CV overlaps raw completely), so
  GPT-2 mean/CV perplexity does not separate human from AI text on this
  data. The composite `ai_score` proxy is therefore not usable for
  candidate selection or public claims. Caveat: the control is a single
  text, so this is a failed separation check, not a proof that no local
  detector can work.
- `generate` still exits 3 without a BYOK key. Nothing was generated or
  charged. Unit tests use fake detectors/clients and prove selection
  logic only. 28 tests pass.

To finish Phase 6 the owner runs:

1. `pip install binoculars` (pulls torch and downloads GPT-2 + Falcon-7B;
   several GB, once). This is the stronger detector the plan actually
   targets. The GPT-2 ONNX proxy above already failed its separation check.
2. `python scripts/detector_experiment.py baseline --detector binoculars --sentences`
   Check the human control separates from raw inputs before trusting any
   score. If Binoculars also fails on this control set, add per-genre human
   controls before concluding anything, because n=1 control is weak.
3. Set `OPENROUTER_API_KEY`, then
   `python scripts/detector_experiment.py generate --detector binoculars --candidates 3`
4. Rate candidate naturalness blind (shuffled), fill the tables above,
   do the small manual free-detector subset, and only then promote rules
   into a rewrite-v2 prompt.

## Phase 7 manual rounds (owner detector testing)

Protocol: one named detector (fill in below), texts of 300+ words, at
least 10 essays across genres with academic reported separately. For each
text: score the original, humanize (record strength + model), score the
output. Any text still at 30% AI or higher: paste the detector's flagged
sentences into flagged-sentence mode, retest, record as a new row.

Detector name: QuillBot AI Detector (model v7.1.0) for round 1; GPTZero and Grammarly (versions not shown to owner) for round 2. Detectors disagree sharply on humanized text, so every row names its detector and percentages are never averaged across detectors.

| Date | Genre | Words | Model | Strength | Original AI% | Round 1 AI% | Flagged-mode AI% | Naturalness 1-5 | Notes |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-14 | academic (Jane Eyre analysis) | 190 | TBD (owner to confirm) | TBD (owner to confirm) | TBD (not recorded) | 7% AI, 93% human-written, 0% AI-refined | n/a | TBD | Preliminary single round. Below the 300-word protocol. QuillBot is a lenient detector, so treat as encouraging, not proof. Repeat at 300+ words with original scored first. |
| 2026-12-14 | essay (round 2b) | TBD (not provided) | TBD (not provided) | full rewrite, no flagged loop yet | TBD (not recorded) | 100% AI on GPTZero | n/a (not run yet) | TBD | Owner report confirmed in chat 2026-12-14. Also stored in evals/rounds.jsonl via record_round.py add. Flagged loop is the next experiment, not yet run. |

Success bar for the phase: median AI% under 30 across the set, with
faithfulness failures and naturalness scores disclosed. No per-text
guarantee is made from this data.

## Phase 8 (2026-12-14, later): Grubby finding, GPTZero primary, free models only

Grubby.ai is not open source. It is a closed commercial SaaS; its public method (strength levels, sentence-level variation, detector-named modes) matches what Phase 7 already implements, and independent tests found its output still flagged near 100% AI by GPTZero, Originality.ai, Winston AI, and Copyleaks while passing ZeroGPT, QuillBot, and Writer. Its "watermark removal" claim is marketing language. No code or technique was reused from it, and none is available to reuse. Do not re-research this.

Locked decisions: GPTZero is the primary tuning detector (QuillBot secondary sanity only, percentages never averaged across detectors). Free models only, no exceptions, including tests; every result is a free-model result. Next scan spend is the flagged-mode loop on the round 2 essay that scored 100% AI on GPTZero.

Tooling added for owner rounds:

- `python scripts/record_round.py add --detector GPTZero --file <essay> --genre academic --model <model-id> --strength deep --original-pct <n> --output-pct <n> --flagged-pct <n> --naturalness <1-5>`
- `python scripts/record_round.py summary` prints per-detector median/min/max from `evals/rounds.jsonl`.
- Fixed interim probe: `evals/probe-essay.txt` (336 words, creative genre, the only 300+ word text in the repo). Replace it with the owner's own 300+ word essay for album-level decisions; keep using the same probe within any single comparison.
- Prompt v3 exists as an experimental draft (`skills/humanizer/prompts/rewrite-v3.md`, CLI only via `--prompt-version rewrite-v3`) adding one rule family: sentence-opener diversity. It is not the website or CLI default. It earns promotion only from a recorded round where it moves GPTZero without breaking gates.

Round 3 pending owner run: flagged loop on the round 2 essay. Record with record_round.py (detector GPTZero, strength flagged, original-pct 100, flagged-pct from rescan). Decision gate: 20+ point drop means targeted repair works and gets tuned next. Under 10 points means sentence repair is insufficient against GPTZero and prompt v3 structural work comes first. Between: repeat once on a second essay.

Round 2 (2026-12-14): a second humanized essay scored 100% AI on GPTZero
and 100% AI on Grammarly (owner reported percentages only; word count,
model, strength, and the original essay's scores were not recorded).
Interpretation: QuillBot's 7% on round 1 does not generalize across
detectors. GPTZero in particular keys on perplexity and burstiness
patterns that a single rewrite pass often keeps. Next step for this text
is the flagged-sentence loop: paste GPTZero's highlighted sentences into
flagged mode, rewrite only those, and rescan. Recorded as a failure data
point on purpose; the benchmark only means something if misses stay in.

## Phase 9 status (2026-12-14, later)

Gate helper implemented (`python scripts/record_round.py gate --original-pct 100 --flagged-pct <rescan>`): drop of 20+ points prints repair_works, under 10 prints repair_insufficient, between prints repeat_once. Round 2b recorded in `evals/rounds.jsonl` (GPTZero output 100%, known fields only). Round 3 flagged loop still pending owner run on Tinkering code, which now includes the merged updated website from Web-UI. No prompt change ships until round 3 lands and the gate computes a verdict.
