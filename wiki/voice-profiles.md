# Voice Profiles (Phase 3 Feature)

## Concept

Optional one-time setup: user provides a writing sample (500-2000 words). Skill extracts stylometric fingerprint and applies as soft constraints during rebuild.

## Extraction (from sample)

| Feature | Method | Use in Rebuild |
|---------|--------|----------------|
| Avg sentence length | `statistics.mean` | Target ±20% |
| Sentence length CV | `statistics.stdev/mean` | Target ±0.05 |
| Short sentence % | count ≤8 words | Target ±2% |
| Long sentence % | count ≥30 words | Target ±2% |
| Avg word length | mean(len(word)) | Target ±0.3 |
| Connector habits | freq of "Moreover," etc. | Preserve or avoid |
| Contraction rate | count contractions | Match |
| First-person rate | "I/me/my" per 1k | Match |
| Paragraph length CV | SD/mean of para words | Target ±0.05 |
| Vocab preferences | Top 50 non-stopwords | Prefer in rewrites |
| Punctuation rhythm | comma/semicolon/dash freq | Match |

## Storage

- `~/.humanizer/voice_profile.json` (local only, never transmitted)
- Schema:
```json
{
  "version": "1.0",
  "created": "2026-12-08",
  "sample_words": 1247,
  "metrics": { ... },
  "top_vocab": ["word1", "word2", ...],
  "connector_prefs": {"moreover": 0.02, "however": 0.05, ...}
}
```

## Application During Rebuild

**Soft constraints** (not hard rules — human-profile thresholds still primary):
- When choosing between synonyms, prefer user's vocab
- When splitting/merging sentences, nudge toward user's length distribution
- When adding connectors, use user's preferred ones
- Paragraph breaks follow user's rhythm

**Implementation:** Add `apply_voice_profile(draft, profile)` step after rebuild, before measure/audit. Returns adjusted draft.

## CLI / Skill Interface

```bash
# Create profile
python scripts/voice_profile.py create --sample my_writing.txt

# Use profile
python scripts/humanize.py input.txt --voice-profile ~/.humanizer/voice_profile.json
```

```
/humanizer --voice-profile ~/.humanizer/voice_profile.json <paste>
```

## Privacy

- Sample processed locally only
- Profile never leaves user's machine
- No telemetry, no cloud sync
- User can delete: `rm ~/.humanizer/voice_profile.json`

## Validation

- A/B test: same input, with vs without profile → measure.py score
- Target: Profile-using version passes same or more checks
- Human raters: blind comparison, prefer profiled version