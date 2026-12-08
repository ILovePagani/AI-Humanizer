# Phase 2: Claude.ai Skill Package

**Goal:** Publish installable `.skill` file for claude.ai
**Depends on:** Phase 1 complete (detector-validated skill)

## Packaging Requirements

From CLAUDE.md: "Package for claude.ai: zip the `skills/humanizer` folder as `humanizer.skill` (SKILL.md at the top of a `humanizer/` directory)."

### Required Files in Package

```
humanizer.skill/
├── SKILL.md              # Main skill definition (already exists)
├── references/
│   ├── ai-patterns.md    # Wikipedia catalog
│   ├── human-profile.md  # Measured thresholds
│   └── college-writing.md # Academic mode
├── scripts/
│   ├── measure.py        # Scoring script
│   └── audit.py          # Pattern flagger
└── config/               # NEW: extracted thresholds
    ├── thresholds.json
    └── vocab.json
```

### Missing for Publication

- [ ] **README.md** — Install for Claude Code & claude.ai, limits, before/after example
- [ ] **LICENSE** — MIT (discussed for similar project)
- [ ] **CHANGELOG.md** — Version history
- [ ] **Attribution** — Wikipedia CC BY-SA 4.0, Herbold et al. dataset, Brown Corpus
- [ ] **Config extraction** — From Phase 1

### Skill Metadata

- Name: `humanizer`
- Description: "Rewrites text so it reads like a person wrote it"
- No user-facing config needed (works zero-setup)
- Optional: voice file path via env var or config

### Distribution

- GitHub Releases: attach `humanizer.skill` zip
- claude.ai skill marketplace (when available)
- Installation doc: `claude /skill install humanizer.skill` or drag-drop

## Success Criteria

- [ ] Skill installs cleanly on claude.ai
- [ ] `/humanizer <paste>` works end-to-end
- [ ] All Phase 1 detector validation carries over
- [ ] Documentation clear for non-technical users