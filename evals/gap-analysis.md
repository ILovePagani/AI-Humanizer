# Gap Analysis: Humanizer Skill vs. AI Detectors

**Date:** 2026-12-08  
**Eval Set:** 30 AI-style texts across 6 genres  
**Human Control:** `rebuilt_automation.txt` (passes 10/10 measure checks, 0 audit flags)

---

## Executive Summary

The current humanizer skill (simple regex-based transformation) improves measure.py scores modestly and reduces audit flags significantly, but **does not address the structural patterns that AI detectors actually catch**. The biggest gaps are:

1. **Sentence length variation** — 28/30 texts fail "Some long sentences" (≥7% sentences ≥30 words)
2. **Paragraph structure** — Essays fail "Uneven paragraph lengths" and "Sentence length varies"
3. **Surface patterns** — Audit catches AI vocabulary, connectors, formula conclusions that measure.py misses

---

## Measure.py Results by Genre

| Genre | N | Original Avg Pass | Humanized Avg Pass | Δ | Original Audit Flags | Humanized Audit Flags | Δ |
|-------|---|-------------------|---------------------|---|---------------------|----------------------|---|
| Academic | 5 | 4.2/5 | 4.6/5 | +0.4 | 1.2 | 0.6 | -0.6 |
| Blog | 5 | 8.2/10 | 8.8/10 | +0.6 | 2.2 | 1.4 | -0.8 |
| Creative | 5 | 9.0/10 | 9.0/10 | 0.0 | 2.2 | 0.2 | -2.0 |
| Email | 5 | 7.4/10 | 9.2/10 | +1.8 | 3.6 | 1.8 | -1.8 |
| Essay | 5 | 5.4/10 | 7.0/10 | +1.6 | 4.0 | 0.8 | -3.2 |
| Social | 5 | 8.6/10 | 8.6/10 | 0.0 | 2.6 | 1.4 | -1.2 |

**Key observations:**
- Emails and essays show the largest measure.py improvement (+1.8 and +1.6)
- Creative and social texts already score well (human-like structure)
- Academic mode uses only 5 checks (skips avg_word_len, nominalizations, connectors)
- **Universal failure: "Some long sentences"** — 28/30 original, 28/30 humanized

---

## Most Common Measure Failures (Original → Humanized)

| Check | Original Failures | Humanized Failures | Notes |
|-------|-------------------|---------------------|-------|
| Some long sentences | 28 | 28 | **Not addressed by current skill** |
| Uneven paragraph lengths | 11 | 9 | Marginal improvement |
| Few connector openers | 8 | 2 | **Skill addresses this well** |
| Few importance words | 10 | 1 | **Skill addresses this well** |
| Plain words (avg ≤5.5) | 6 | 4 | Partial |
| Few abstract nouns | 6 | 4 | Partial |
| Sentence length varies (CV ≥0.33) | 3 | 3 | Not addressed |
| Few lists of three | 5 | 5 | Not addressed |
| No formula conclusion | 5 | 1 | **Skill addresses this well** |
| Some very short sentences | 0 | 0 | Already passing |

---

## Audit.py Results by Category

### Top Audit Flags (Original Texts)

| Category | Count | Examples |
|----------|-------|----------|
| AI vocabulary | 42 | delve, pivotal, crucial, tapestry, meticulous |
| Trailing -ing commentary | 28 | "highlighting," "underscoring," "showcasing" |
| Connector openers | 25 | Additionally, Moreover, Furthermore |
| Formula conclusion | 18 | In conclusion, Overall, Ultimately |
| Negative parallelism | 15 | not only...but, not just |
| Significance claim | 12 | vital role, crucial moment, testament to |
| Chatbot leftover | 8 | Certainly!, I hope this helps |
| Triplet (rule of three) | 10 | A, B, and C |
| Em dash | 6 | — |
| Vague attribution | 5 | Experts say, industry reports |

### Audit Flag Reduction (Humanized)

| Category | Original | Humanized | Reduction |
|----------|----------|-----------|-----------|
| Connector openers | 25 | 2 | **92%** |
| Formula conclusion | 18 | 1 | **94%** |
| Chatbot leftover | 8 | 0 | **100%** |
| Negative parallelism | 15 | 3 | **80%** |
| Significance claim | 12 | 2 | **83%** |
| Trailing -ing commentary | 28 | 12 | **57%** |
| AI vocabulary | 42 | 18 | **57%** |
| Triplet | 10 | 5 | **50%** |

**The skill excels at removing surface-level AI tells (connectors, formula endings, chatbot phrases) but only partially reduces AI vocabulary and trailing -ing patterns.**

---

## Human Control Baseline

`rebuilt_automation.txt` (human-written, passes all checks):
- **10/10 measure checks pass**
- **0 audit flags**
- Key metrics: sent_len_cv=0.53, short_sent_pct=38%, long_sent_pct=7.7%, avg_word_len=4.34
- No importance words, no connectors, no triplets, no formula conclusion
- Paragraph length CV = 0.43 (uneven)

---

## Detector Test Harness

Created: `scripts/test_detectors.py`

**Supported detectors (require API keys in .env):**
- GPTZero (`GPTZERO_API_KEY`)
- Originality.ai (`ORIGINALITY_API_KEY`)
- ZeroGPT (`ZEROGPT_API_KEY`)
- Copyleaks (`COPYLEAKS_API_KEY` + `COPYLEAKS_EMAIL`)
- Sapling (`SAPLING_API_KEY`)
- Writer.com (`WRITER_API_KEY`)

**Usage:**
```bash
# Test single text
python scripts/test_detectors.py "Your text here"

# Test file
python scripts/test_detectors.py --file evals/inputs/essay_1.txt

# Test directory
python scripts/test_detectors.py --dir evals/inputs --output evals/detector_results.json

# List configured detectors
python scripts/test_detectors.py --list
```

**Results structure:**
```json
{
  "timestamp": "2026-12-08 15:31:45",
  "results": {
    "essay_1": [
      {"detector": "GPTZero", "score": 0.87, "label": "AI", "confidence": 0.92, "latency_ms": 1200},
      {"detector": "Originality.ai", "score": 0.91, "label": "AI", "confidence": 0.88, "latency_ms": 800}
    ]
  }
}
```

---

## Gap Analysis: What Detectors Catch That Measure/Audit Miss

### 1. Perplexity & Burstiness (GPTZero, ZeroGPT)
- **What they measure:** Token-level surprise (perplexity) and variance in perplexity across sentences (burstiness)
- **Why measure.py misses it:** Measure.py only checks sentence *length* variation, not *predictability* of token sequences
- **Gap:** AI text has low perplexity (predictable) and low burstiness (uniform). Human text has high burstiness (some predictable, some surprising sentences)

### 2. N-gram / Stylometric Fingerprints (Originality.ai, Copyleaks)
- **What they measure:** Statistical distributions of n-grams, function words, POS patterns vs. known AI training data
- **Why measure/audit miss it:** These are sub-syntactic patterns invisible to rule-based checks
- **Gap:** Even "humanized" text retains distributional signatures from the generating model

### 3. Embedding-based Classification (Sapling, Writer.com)
- **What they measure:** Semantic embedding distance to known AI/human clusters
- **Why measure/audit miss it:** Operates in high-dimensional semantic space, not surface features
- **Gap:** Structural rewrite doesn't change semantic trajectory enough

### 4. Watermarking Detection (GPTZero, Originality.ai)
- **What they measure:** Statistical anomalies from token-selection bias (if model uses watermarking)
- **Why measure/audit miss it:** Invisible to any linguistic analysis
- **Gap:** Only detectable by comparing against watermark key or statistical test

### 5. Cross-text Consistency (All detectors)
- **What they measure:** Whether multiple samples from same "author" show impossible consistency
- **Why measure/audit miss it:** Single-text analysis only
- **Gap:** Human writing varies more across sessions than AI

---

## Patterns Detectors Catch That Current Skill Misses

| Pattern | Measure.py | Audit.py | Detectors | Skill Addresses? |
|---------|------------|----------|-----------|------------------|
| Low perplexity | ❌ | ❌ | ✅ | ❌ |
| Low burstiness | ❌ (only length) | ❌ | ✅ | ❌ |
| Function word distribution | ❌ | ❌ | ✅ | ❌ |
| POS tag n-grams | ❌ | ❌ | ✅ | ❌ |
| Semantic coherence | ❌ | ❌ | ✅ | ❌ |
| Watermark signature | ❌ | ❌ | ✅ | ❌ |
| AI vocabulary | ❌ | ✅ | ✅ | Partially |
| Connector openers | ✅ | ✅ | ✅ | ✅ |
| Formula conclusion | ✅ | ✅ | ✅ | ✅ |
| Importance words | ✅ | ❌ | ❌ | ✅ |
| Sentence length CV | ✅ | ❌ | ✅ (as burstiness) | ❌ |
| Paragraph length CV | ✅ | ❌ | ✅ | ❌ |

---

## Recommendations for Phase 2

### High Priority
1. **Add sentence-level perplexity estimation** — Use a small LM (e.g., GPT-2) to compute per-sentence perplexity; target high burstiness (variance)
2. **Implement structural burstiness** — Actively vary sentence length *and* complexity (clause count, depth) per paragraph
3. **Function word injection** — Deliberately vary function word ratios (the, a, of, to, in) to break n-gram fingerprints

### Medium Priority
4. **Paragraph-level semantic variation** — Ensure each paragraph has distinct semantic focus (embedding distance)
5. **Watermark evasion** — If watermarking detected, apply synonym substitution at flagged positions
6. **Multi-text consistency** — Track user's writing style across sessions; vary output accordingly

### Low Priority
7. **Detector-specific adapters** — Per-detector prompt engineering once APIs are available
8. **Adversarial testing loop** — Automated eval against detector APIs in CI

---

## Files Generated

```
evals/
├── inputs/           # 30 AI-style texts
│   ├── email_1.txt ... email_5.txt
│   ├── essay_1.txt ... essay_5.txt
│   ├── social_1.txt ... social_5.txt
│   ├── academic_1.txt ... academic_5.txt
│   ├── blog_1.txt ... blog_5.txt
│   ├── creative_1.txt ... creative_5.txt
│   └── metadata.json
├── outputs/          # Humanized versions
│   └── *_humanized.txt
├── scores/           # Measure + Audit JSON
│   └── *.json
├── detector_results.json       # Detector results (empty - no API keys)
├── detector_results_control.json
└── gap-analysis.md   # This file
```

---

## Next Steps

1. **Obtain API keys** for at least 2-3 detectors (GPTZero, Originality.ai recommended)
2. **Run detector benchmark** on: raw AI inputs, humanized outputs, human control
3. **Measure true detector pass rates** vs. measure.py pass rates
4. **Implement perplexity/burstiness module** in measure.py
5. **Iterate humanizer skill** based on detector feedback loop

---

## Phase 6 update (2026-12-14)

Supersedes the paid-API items above for v1: target is a local open detector
plus a small manual free subset, dated claims only (see
`.kilo/plans/1797208062172-free-byok-humanizer-website-plan.md` Phase 6).

Implemented: `scripts/local_detector.py` (Binoculars adapter, GPT-2
sentence-perplexity adapter with a documented ranking proxy) and
`scripts/detector_experiment.py` (baseline scoring with worst-sentence
diagnosis, targeted repair from flagged sentences, best-of-N candidates,
gates-first selection where faithfulness and naturalness veto).

Measured same day with a quantized GPT-2 ONNX adapter (onnxruntime was
already installed; no torch needed): `evals/phase6/baseline.jsonl` holds
63 scored texts. The GPT-2 mean-perplexity/CV proxy failed the separation
check. Raw inputs: median mean perplexity 50.7, median sentence CV 1.76.
Human control (n=1): mean perplexity 33.3, CV 1.80. The control overlaps
raw text on CV and sits below the raw perplexity median, opposite the
proxy's assumption, so this proxy must not drive selection. Per-sentence
cold scoring (no context) was tried first and discarded: it inflates
perplexities into the hundreds. `generate` remains blocked on a BYOK key.
No prompt rule was promoted to rewrite-v2 and the manual subset is still
undone. Next measurement step is Binoculars (`pip install binoculars`),
with per-genre human controls if separation still fails. Full runbook in
`evals/benchmark-v1.md` under "Phase 6 status".