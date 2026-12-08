# Phase 1: Detector Optimization

**Goal:** Current humanizer output passes major AI detectors (GPTZero, Originality.ai, Turnitin, Copyleaks, ZeroGPT)
**Status:** Not started
**Depends on:** Baseline assessment complete

## Strategy

The human-profile (burstiness, vocabulary, structure) is necessary but not sufficient for detector evasion. Detectors also use:
- Perplexity (predictability of next token)
- N-gram distributions
- Embedding-space classifiers
- Watermark detection (for some models)

Our skill rebuilds structure. We need to verify and augment.

## Work Streams

### 1. Eval Set Construction (Week 1)
- [ ] Collect 20-30 AI-generated texts across genres:
  - [ ] 5 emails (professional, casual, cold outreach)
  - [ ] 5 essays (argumentative, literary analysis, personal)
  - [ ] 5 social posts (LinkedIn, Twitter/X, Instagram caption)
  - [ ] 5 academic paragraphs (literature review, methods, discussion)
  - [ ] 5 blog/marketing copy (product desc, how-to, thought leadership)
  - [ ] 5 creative (story opening, dialogue, scene)
- [ ] Sources: ChatGPT-4o, Claude, Gemini, Llama — current models
- [ ] Save to `evals/inputs/` with metadata (model, prompt, genre, date)
- [ ] Run current skill on each → `evals/outputs/`
- [ ] Score with `measure.py` + `audit.py` → `evals/scores/`
- [ ] Blind human read (rate 1-5 naturalness) → `evals/human/`

### 2. Detector Benchmarking (Week 1-2)
- [ ] Identify 3-5 accessible detectors with APIs or web interfaces
- [ ] Build test harness: `scripts/test_detectors.py`
  - Input: text → run through detector → save score/verdict
  - Batch mode for eval set
- [ ] Run on: raw AI text (baseline), humanized output, human control texts
- [ ] Record: detector name, score, verdict, confidence
- [ ] Target: humanized output scores "human" on ≥4/5 detectors

### 3. Gap Analysis (Week 2)
- [ ] Compare detector failures vs. measure/audit passes
- [ ] Identify patterns detectors catch that we miss:
  - [ ] Perplexity too low? → Add controlled unpredictability
  - [ ] N-gram signatures? → Vary collocations
  - [ ] Embedding clusters? → Shift semantic framing
  - [ ] Watermarks? → Not applicable (we don't generate, we rewrite)
- [ ] Document findings in `evals/gap-analysis.md`

### 4. Pattern Augmentation (Week 2-3)
Based on gap analysis, extend skill:
- [ ] Add perplexity-increasing rewrites (rare but valid word choices)
- [ ] Add n-gram variation (synonym substitution at collocation level)
- [ ] Add semantic reframing (change abstract→concrete, passive→active)
- [ ] Add micro-style variations (contraction patterns, comma rhythms)
- [ ] Each addition: measure.py + audit.py must still pass

### 5. Config Extraction (Week 3)
- [ ] Move all thresholds to `config/thresholds.json`
- [ ] Move word lists to `config/vocab.json`
- [ ] Update `measure.py` and `audit.py` to load config
- [ ] Add `--config` flag to both scripts
- [ ] Version config with schema validation

### 6. Regression Testing (Week 3-4)
- [ ] CI pipeline: pytest + measure/audit on eval set + detector spot-check
- [ ] Add GitHub Action: `.github/workflows/test.yml`
- [ ] Gate: all eval outputs pass measure.py + audit.py
- [ ] Gate: detector pass rate ≥80% on eval set

## Success Criteria

| Metric | Target |
|--------|--------|
| measure.py pass rate on eval outputs | 100% |
| audit.py clean rate on eval outputs | ≥90% (some triplets OK) |
| Detector "human" verdict rate | ≥80% across 5 detectors |
| Human naturalness rating (blind) | ≥4.0/5.0 average |
| No regression on existing tests | 6/6 tests pass |

## Risks

- **Detector arms race** — Detectors update; we need ongoing monitoring
- **Over-optimization** — Text becomes unnatural to humans while passing detectors
- **False confidence** — Passing 5 detectors ≠ passing all future detectors
- **Legal/ethical** — "Undetected" marketing dangerous; frame as "writing quality"

## Mitigation

- Frame all detector work as "writing quality validation"
- Keep human naturalness as primary metric; detectors secondary
- Schedule monthly re-benchmark against current detectors
- Add disclaimer: no guarantee against any specific detector