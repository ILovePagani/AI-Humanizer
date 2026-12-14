# Humanizer

A Claude skill that rewrites text so it reads like a person wrote it. The user pastes text and gets text back. No questions, no setup, no required details. The goal is to publish this on GitHub as a high-quality open-source project.

## Hard requirements from the owner

- Default flow is paste text, get humanized text. Never ask the end user for specifics, samples, or settings. A voice file is allowed only as optional one-time setup.
- Never invent facts, anecdotes, quotes, statistics, or sources to make text feel specific. Use only what the input holds, plus well-known verifiable facts about its named subject.
- Don't add typos or sloppy grammar.
- Position it as a writing-quality tool. No marketing or features aimed at beating AI detectors, and no promise that any detector will pass the output. The README says users decide how to use it, and the license carries no warranty.
- The owner talks directly and informally and pushes back on vague or condescending explanations. Be exact and brief.
- Anything you write for this repo (README, docs, commit messages) must follow the skill's own rules: no AI-writing patterns, no em dashes, no bold-label bullets.

## Layout

    skills/humanizer/            the skill (source of truth)
      SKILL.md                   workflow and writing rules
      references/ai-patterns.md  Wikipedia "Signs of AI writing" catalog
      references/human-profile.md  measured human vs ChatGPT profile and thresholds
      references/college-writing.md  college, AP, and SAT findings
      scripts/measure.py         scores a draft on 10 checks (--genre academic for college text)
      scripts/audit.py           flags surface patterns (--genre academic relaxes 3 categories)
    research/analyze.py          corpus analysis (see research/README.md for data setup)
    tests/                       pytest, fixtures are my own AI-style and rebuilt essays
    setup.sh                     links the skill into .claude/skills for this project

## Commands

    ./setup.sh                                   # once
    python -m pytest -q tests
    python skills/humanizer/scripts/measure.py draft.txt [--genre academic] [--json]
    python skills/humanizer/scripts/audit.py draft.txt [--genre academic]
    claude   # then: /humanizer <paste text>

Package for claude.ai: zip the `skills/humanizer` folder as `humanizer.skill` (SKILL.md at the top of a `humanizer/` directory).

## What the data says (so far)

- Source data: Herbold et al. 2023 (90 German high-school essays vs ChatGPT-3.5 and GPT-4 on the same topics), the Brown Corpus, and a close read of 6 BU prize essays, 10 Ivy application essays, 3 AP Literature responses, and 4 SAT essay samples.
- Biggest separators: sentence-length spread (SD / mean 0.36 student vs 0.26 GPT-4), paragraph-length spread (0.32 vs 0.16), importance words (3.4 vs 12.8 per 1,000), connector openers (6.3 vs 17.3 per 100 sentences), formula conclusions (60% vs 92%), lists of three (4.9 vs 14.6 per 1,000), words per letter and abstract nouns.
- Not separators: em dashes (rare in both), "not only X but Y".
- Measure.py results: students pass 74%, GPT-3.5 2%, GPT-4 0%. Brown human prose passes 99% to 100%. Thresholds were set on the same data, so real-world numbers will be lower.
- Top human timed essays (AP, SAT) contain many Wikipedia-list tells (trailing -ing analysis, formula conclusions). Density and generic content are the signal, not any single pattern.

## Known weaknesses

- Thresholds are untested on real college essays. The college and exam essays were read, not measured, because copying copyrighted text into files isn't allowed here.
- Data is 2023-era ChatGPT and non-native student writers. Newer models write differently.
- The measure can't hear awkward phrasing. Sentences that read oddly (the "Yoda" problem) pass the script, so the skill has a read-aloud step.
- Short texts (under 150 words) get numbers but no verdict.
- audit.py's triplet check is noisy.

## Next steps, in order

0. Locked plan (`.kilo/plans/1797208062172-free-byok-humanizer-website-plan.md`): BYOK LLM engine (OpenRouter/OpenAI/Anthropic), at most 2 calls per text, faithfulness gate, static $0 website, free/manual dated benchmark only. No bypass claims, no operator-paid inference, no paid detector APIs. When in doubt, the plan wins over older wiki phases.

1. Build an eval set: 20 to 30 AI-written inputs across emails, essays, posts, and academic paragraphs. Run the skill on each and score with measure.py, audit.py, and a blind human read. Keep results in `evals/`.
2. Calibrate thresholds on real college essays once the owner uploads some. Don't commit those essays.
3. Move patterns and thresholds out of the scripts into a config file (JSON) so they are easy to edit and cite.
4. Optional voice file: one-time saved writing sample, used automatically.
5. Fill out the repo: README (what it does, install for Claude Code and claude.ai, limits, example before and after), LICENSE (ask the owner; MIT was discussed for a similar project), CHANGELOG, CI that runs pytest, attribution for the Wikipedia source (CC BY-SA 4.0) and the datasets.
6. Short-text mode: stop printing FIX lines for texts under 150 words, or label them as hints.
7. Re-run the Wikipedia page fetch to cover the sections that were cut off (citations, miscellaneous, signs of human writing, ineffective indicators, historical indicators).
