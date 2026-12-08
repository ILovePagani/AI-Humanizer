# Current Architecture (as of 2026-12-08)

## Skill Structure

```
skills/humanizer/
├── SKILL.md                    # Workflow + writing rules (source of truth)
├── references/
│   ├── ai-patterns.md          # Wikipedia "Signs of AI writing" catalog
│   ├── human-profile.md        # 10 checks, thresholds, validation data
│   └── college-writing.md      # Academic mode adjustments
├── scripts/
│   ├── measure.py              # 10-check scorer (exit: 0=pass, 1=fail, 2=short)
│   └── audit.py                # Surface pattern flagger (exit: 0=clean, 1=flags)
├── config/                     # PLANNED: extracted thresholds
│   ├── thresholds.json
│   └── vocab.json
└── tests/
    ├── test_scripts.py         # 6 pytest tests (all pass)
    └── fixtures/
        ├── gatsby.txt          # AI-style literary essay
        ├── hamlet.txt          # AI-style literary essay
        ├── frost.txt           # AI-style literary essay
        ├── rebuilt_automation.txt  # Human-style, passes all checks
        └── donne_human_style.txt   # Human-style, 1 triplet flag
```

## Data Flow (Current)

```
User Text
    │
    ▼
[Skill: Humanizer Workflow]
    │
    ├── Read & analyze (genre, audience, facts)
    │
    ├── Choose depth:
    │     ├─ <150 words → Light edit (language rules only)
    │     ├─ Already human → Light edit
    │     └─ AI skeleton (≥3 measure fails) → Rebuild
    │
    ├── Rebuild:
    │     ├─ Lead with strongest concrete point
    │     ├─ Merge/split paragraphs by idea
    │     ├─ Cut announcements/summaries
    │     ├─ Keep all facts, add 0 inventions
    │     └─ Apply writing rules (SKILL.md §26-51)
    │
    ├── Measure (measure.py) → Fix all FIX lines
    ├── Audit (audit.py) → Fix all flags
    ├── Read aloud (mental) → Fix awkwardness
    │
    ▼
Output Text (only the text, no meta)
```

## Key Algorithms

### measure.py — 10 Checks

| Check | Metric | Threshold (general) | Threshold (academic) |
|-------|--------|---------------------|----------------------|
| Sentence length varies | SD/mean | ≥0.33 | ≥0.33 |
| Very short sentences | % ≤8 words | ≥3% | ≥2% |
| Long sentences | % ≥30 words | ≥7% | ≥7% |
| Plain words | Avg word len | ≤5.5 | **SKIPPED** |
| Few abstract nouns | -tion/-ment/etc per 1k | ≤55 | **SKIPPED** |
| Few importance words | per 1k | ≤6 | ≤6 |
| Few connector openers | per 100 sentences | ≤10 | **SKIPPED** |
| Few lists of three | per 1k | ≤8 | ≤8 |
| Uneven paragraphs | SD/mean | ≥0.25 (3+ paras) | ≥0.25 |
| No formula conclusion | Last para opener | Not in list | Not in list |

**Pass:** ≥60% of applicable checks

### audit.py — Pattern Categories

**Always flagged:** AI vocabulary (hard/soft), avoids plain "is", significance claims, promotional, negative parallelism, vague attribution, notability padding, placeholders, chatbot leftovers, disclaimers, em/en dashes, curly quotes, boldface, inline-header lists, horizontal rules, subject lines, title-case headings, triplets

**Skipped in academic:** trailing -ing commentary, AI connectors (Moreover, etc.), closing summary

## Thresholds Source

- **Primary:** Herbold et al. 2023 — 90 German high-school essays (ESL) vs ChatGPT-3.5/4 on same topics
- **Secondary:** Brown Corpus (1961) — 80 academic, 75 literary, 27 editorial ~2k words each
- **Tertiary:** Close reading of 6 BU prize essays, 10 Ivy app essays, 3 AP Lit, 4 SAT essays

**Validation (on training data):**
- Student essays: 74% pass (6.4/10 checks)
- ChatGPT-3.5: 2% pass (2.8/10)
- GPT-4: 0% pass (1.7/10)
- Brown human prose: 99-100% pass (academic mode)

**Caveats:** Thresholds set on same data (optimistic), 2023 models, ESL baseline, no detector validation.

## Extension Points (for Phase 1-3)

1. **Config extraction** — Move all constants to JSON
2. **Detector feedback loop** — Add `detector_score()` to measure output
3. **Voice profile** — Add `apply_voice_profile(text, profile)` step in rebuild
4. **Genre configs** — Per-genre threshold overrides in config
5. **Streaming** — Generator-based rewrite for long texts

## New Scripts (2026-12-08)

- `scripts/humanize.py` — Programmatic humanizer (CLI + function API)
- `scripts/test_detectors.py` — Detector harness (GPTZero, Originality.ai, Sapling, stubs for others)
- `scripts/run_eval.py` — Automated eval pipeline (humanize → measure → audit → summary)