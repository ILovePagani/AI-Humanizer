# Humanizer

Humanizer rewrites text so it reads like a person wrote it. Paste text in, get rewritten text out. It is a writing quality tool, free and open source. It does not promise that any AI detector will pass the output, because no tool can promise that. Detectors change, they disagree with each other, and they sometimes flag text a person wrote. What this tool does promise is narrower and measurable: the rewrite keeps your facts, removes common machine writing patterns, and is scored against a profile taken from real human writing. Before and after scores are published with dates in `evals/benchmark-v1.md`.

## Use it on the web

The website in `web/` is a static page with no server and no accounts. You bring your own API key from OpenRouter, Google Gemini, Groq, OpenAI, or Anthropic. Your key stays in your browser (localStorage), and your text goes only to the provider you choose. OpenRouter, Gemini, and Groq all have free tiers, so a rewrite can cost you nothing; when one free quota runs dry for the day, switch providers instead of paying. Calls per text depend on strength and length, with a hard cap of five including retries. The site shows the scores and any faithfulness warnings before you copy the result.

To run the site yourself, serve the `web/` folder with any static file server, or deploy it to a free static host such as Cloudflare Pages or GitHub Pages. It costs nothing to host because there is no backend.

## Use it with Claude

Install the skill from `skills/humanizer/` (zip that folder as `humanizer.skill` for claude.ai, or link it into `.claude/skills` for Claude Code with `./setup.sh`). Then paste text after `/humanizer` and the model does the rewrite following `SKILL.md`, then checks it with `measure.py` and `audit.py`.

## Use it from the command line

Set one key in your environment (never commit a `.env` file; it is gitignored):

```
OPENROUTER_API_KEY=...   (or GOOGLE_API_KEY=... / GEMINI_API_KEY=..., GROQ_API_KEY=..., OPENAI_API_KEY=..., ANTHROPIC_API_KEY=...)
python scripts/humanize.py yourtext.txt
python scripts/humanize.py yourtext.txt --genre academic --provider openrouter --model <model-id>
python scripts/humanize.py yourtext.txt --json
```

Texts over 3,000 words are rejected with a message to split by section. With no key configured the CLI exits with an error unless you pass `--light-fallback`, which applies surface fixes only and cannot rebuild a text properly. Treat that mode as a light edit, not a rewrite.

## How it works

The rewrite itself is done by the language model you supply, following the locked rules in `skills/humanizer/prompts/rewrite-v1.md`: never invent facts, quotes, numbers, or sources; keep every number, name, and quoted span; cut announcement and summary sentences; vary sentence and paragraph length where the content earns it; plain words; no formula conclusions.

After the model writes, deterministic checks score the result. `measure.py` runs twelve structural checks (sentence and paragraph length spread, plain words, importance words, connectors, triplets, formula conclusions, and a word-list burstiness heuristic that is not real model perplexity). `audit.py` flags surface patterns from Wikipedia's "Signs of AI writing" catalog. A faithfulness gate checks that numbers, names, and quoted spans survived.

Rewrites come in three strengths. Light makes surface fixes with one call. Standard and Deep generate three candidates and keep the best by faithfulness, measure score, and audit flags, with a hard cap of five provider calls per text including retries. Deep adds one targeted repair pass naming the specific failed checks. Texts over 1,000 words are split at paragraph boundaries and rewritten section by section. There is also a flagged-sentence mode: paste sentences your own detector flagged, and only those sentences are rewritten while everything else stays word for word. Thresholds and word lists live in `skills/humanizer/config/` as JSON so the Python CLI and the website JavaScript port share one source, with parity tests that fail if they drift.

## Limits

The targets come from 90 German high school essays and ChatGPT-3.5 and GPT-4 essays from 2023 (Herbold et al.), the Brown Corpus from 1961, and close reads of prize and exam essays. Thresholds were set on that same data, so real world pass rates will be lower than internal test numbers, and newer models write differently. Short texts under 150 words get a light edit and hint scores, not a verdict. Scores are English only. Passing the profile means the text has human structural features. It does not guarantee any detector verdict, and nothing here is marketed as detector evasion. How output is used is the user's decision.

## Contributing

Run `python -m pytest -q tests` before opening a change. Rules that protect quality: never add code that inserts filler sentences or random synonym swaps into someone's text; changes to scoring must land in Python and JavaScript together with parity tests; docs in this repo follow the skill's own writing rules (no AI patterns, no em dashes); never commit API keys, `.env` files, or copyrighted sample essays.

## Attribution

Pattern catalog adapted from Wikipedia, "Signs of AI writing" (CC BY-SA 4.0). Threshold data from Herbold et al. 2023 and the Brown Corpus. See `wiki/` for project history and decisions.

## License

MIT. See `LICENSE`. No warranty. The software is provided as is.
