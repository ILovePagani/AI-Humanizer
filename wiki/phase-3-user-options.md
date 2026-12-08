# Phase 3: User Options & Configuration

**Goal:** Add user-facing options while keeping zero-setup default
**Depends on:** Phase 2 (skill published)

## Design Principle

**Default = current behavior (no questions, no setup).** Options are opt-in only.

## Planned Options

### 1. Genre/Mode (extends existing `--genre academic`)
- `general` (default) — essays, posts, emails
- `academic` — college papers, literary analysis
- `exam` — AP/SAT timed essays (stricter on formula conclusions)
- `creative` — fiction, narrative, dialogue
- `business` — emails, reports, proposals
- `casual` — texts, DMs, social captions

### 2. Intensity
- `light` — Language rules only, keep structure (current "light edit")
- `standard` (default) — Rebuild if ≥3 measure checks fail
- `aggressive` — Always rebuild, maximize human-profile score

### 3. Voice Profile (optional one-time setup)
- User provides 500-2000 word writing sample
- Skill extracts: avg sentence length, vocab preferences, connector habits, paragraph rhythms
- Applies as soft constraints during rebuild
- Stored locally, never transmitted

### 4. Output Format
- `plain` (default) — Plain text, no markdown
- `markdown` — Preserve input markdown structure
- `json` — Structured: `{text, metrics, changes, warnings}`

### 5. Detector Awareness (advanced)
- `standard` — Optimize for human-profile (current)
- `paranoid` — Additional perplexity/n-gram variation (may reduce readability)
- `off` — No detector-specific optimization

## Implementation

### Config File: `config/user-options.json`
```json
{
  "genre": "general",
  "intensity": "standard",
  "voice_profile_path": null,
  "output_format": "plain",
  "detector_awareness": "standard"
}
```

### CLI Flags (for scripts)
```bash
python scripts/humanize.py input.txt --genre academic --intensity light --json
```

### Skill Invocation (future)
```
/humanizer --genre academic --intensity light <paste>
```
Or via skill config file in `.claude/skills/humanizer/config.json`

## Success Criteria

- [ ] All options work via CLI and skill
- [ ] Default behavior unchanged (zero config)
- [ ] Voice profile improves measure.py score on user's own texts
- [ ] Options documented in README