# Humanizer Project Wiki

**Project Goal:** Open-source undetected AI humanizer, free for everyone
**Started:** 2026-12-08
**Repo:** `C:\Users\griffith\Downloads\humanizer-project\humanizer-project`

## Project Phases

1. **[Phase 1: Detector Optimization](phase-1-detector-optimization.md)** — Optimize current humanizer to pass AI detector tests
2. **[Phase 2: Claude.ai Skill](phase-2-claude-ai-skill.md)** — Package as installable skill for claude.ai
3. **[Phase 3: User Options](phase-3-user-options.md)** — Add configuration options (tone, genre, intensity)
4. **[Phase 4: Website](phase-4-website.md)** — Build public web application

## Core Components

- [Current Architecture](architecture.md) — Skill structure, scripts, thresholds
- [Test Strategy](test-strategy.md) — Eval sets, detector benchmarks, CI
- [Configuration](configuration.md) — JSON config for patterns/thresholds (planned)
- [Voice Profiles](voice-profiles.md) — Optional user writing sample integration (planned)

## Decisions & History

- [2026-12-08: Project kickoff](decisions/2026-12-08-kickoff.md) — Initial goal setting
- [2026-12-08: Baseline assessment](decisions/2026-12-08-baseline.md) — Current skill passes human-profile but untested on detectors

## Subagent Reports

- [2026-12-08: Phase 1 Eval Set & Baseline](subagent-reports/2026-12-08-phase1-eval.md) — Created 27 eval texts, ran humanizer, measured gaps