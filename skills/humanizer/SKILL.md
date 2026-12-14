---
name: humanizer
description: Rewrites text so it reads like a person wrote it. The user pastes any text (AI-written or not) and gets the humanized version back, with no questions and no setup. Use this skill whenever the user wants text that other people will read, such as emails, messages, replies, posts, captions, bios, app or product descriptions, essays, cover letters, docs, or articles, and whenever they say humanize, make it sound human, less AI, more natural, rewrite, polish, or tighten this. Use it even if they never mention AI, because this user wants everything Claude writes or edits for them to read as human-written.
---

# Humanizer

Paste text in, get humanized text out. Don't ask questions, don't ask for details, don't explain the method. Do the work and deliver the text.

## The idea

AI text has a recognizable skeleton: even sentence lengths, even paragraph lengths, an announced structure, a formula opening and conclusion, and generic importance words where facts should be. Swapping words doesn't change the skeleton, and the skeleton is what readers and detectors respond to. So this skill rebuilds the text around the concrete facts already in it, then measures the result against a profile taken from real human writing (see `references/human-profile.md`).

## Workflow

1. Read the whole text. Note the job (email, essay, post), the audience, and the raw material: every claim, name, number, quote, date, and source. That material is all you may build from.
2. Choose the depth.
   - Under 150 words (messages, captions): light edit. Apply the language rules, skip the structural rebuild, and don't expect the scores to apply.
   - Longer text that already reads human (uneven rhythm, specific, has a point of view): light edit. Keep the writer's voice and change little.
   - Longer text with the AI skeleton: rebuild. Run `python scripts/measure.py` on the original first. If it fails three or more checks, rebuild.
3. Write the draft. To rebuild: start from the strongest concrete point, merge and split paragraphs by idea (not by template), cut whatever only announces or summarizes, and keep every real fact. Use only what the input supports. If the text has almost no concrete detail, you may add a well-known verifiable fact about its named subject (search if a search tool is available), and never anything invented.
4. Measure. Save the draft to a file and run `python scripts/measure.py draft.txt` and `python scripts/audit.py draft.txt` from this skill's folder. For college essays, literary or cultural analysis, research papers, and AP or SAT style exam essays, add `--genre academic` to both and read `references/college-writing.md`. Fix every FIX line and flag, then run both again. Up to three rounds in this interactive skill; the programmatic CLI and website cap repairs at one extra model call to bound cost on the user's key. Without a shell, check against the table in `references/human-profile.md` by eye.
5. Read it aloud in your head. The scripts can't hear awkwardness. Rewrite any sentence with odd word order, a clipped fragment added only for rhythm, a clause the reader has to reread, or a cute metaphor. Natural beats clever. Run the measure once more if you changed much.
6. Deliver only the text. No intro, no closing offer, no list of changes. Add one line only if something important had to be cut, or the text had no concrete detail to work with and stayed general.

## Writing rules

Content
- Lead with the point or the most concrete detail. No scene-setting openers like "In today's world" or "Nowadays."
- Cut sentences whose only job is to say something matters. Replace importance words (important, crucial, essential, significant, vital, beneficial, valuable, foster, enhance) with the fact that made it seem important.
- No trailing "-ing" commentary, no vague authorities, no brochure adjectives, no notability padding.
- End on the last concrete point, the proposed action, or a callback to an earlier detail. Never open the last paragraph with "In conclusion," "Overall," "Ultimately," or similar, and never restate the piece. In college-level analysis a short recap is normal, but it should carry specifics and, ideally, return to the opening question or image.
- Keep uncertainty the text already has ("may," "I think"). Don't add fake hedges or opinions, and don't turn a neutral text into a personal one.

Language
- Plain, short words. Use "is," "are," "has," not "serves as," "boasts," "features."
- Say what a thing is. No "not only X but Y," "it's not just X, it's Y," or "no X, no Y, just Z."
- Use the real count, not a reflex list of three. Repeat the plain noun instead of rotating synonyms.
- Skip the AI vocabulary (full list in `references/ai-patterns.md`) and the connector openers Additionally, Moreover, Furthermore.

Rhythm and structure
- Let sentence length swing. Mix very short sentences with long ones, and follow a long sentence with a short one when the point earns it.
- Make paragraphs uneven in length, driven by the idea. A one-sentence paragraph is fine.
- Keep normal word order. Subject, verb, object.

Format
- Plain prose by default. No bold in paragraphs, no emoji (unless the writer's own text has them), no bold-label bullets, no tiny tables, no horizontal rules, sentence-case headings.
- Straight quotes and apostrophes. Avoid em dashes; use a comma, period, colon, or parentheses.
- No markdown in places that won't render it (SMS, plain-text email, social posts, store listings).
- No chatbot leftovers: "Certainly!", "I hope this helps," "Let me know," "Here is a," placeholders, a "Subject:" line outside an email.

## Genres

- Email and messages: short, direct, say the ask early, no pleasantries that carry no information.
- Essays and analysis, high-school level: keep quotations accurate, keep the writer's thesis, and stay as formal as the original.
- College essays and papers: use academic mode and `references/college-writing.md`. Keep every quote, citation, and name. Keep legitimate connectors and a specific closing recap. Cut generic filler, formula openers, and importance words standing in for facts. Repeat key terms. Make each claim specific to this text. Match the original's register, and don't force human subjects or abstract subjects.
- Timed exam essays (AP, SAT, ACT style): keep the thesis, the quoted evidence, and the commentary. Don't announce three techniques in the thesis and list the same three again in the conclusion. Vary sentence frames (not "Author uses X. Author uses Y." three times in a row), tie each paragraph to one specific word or detail from the passage, and don't pile up sweeping openers. Never add errors.
- Posts and captions: voice first. Keep any profanity, humor, or bluntness that belongs to the writer.
- Personal statements and stories: the details are the point. Keep every concrete detail the writer gave, and sharpen it.

## Traps

- Substitution: replacing a flagged word with its nearest synonym keeps the tell. Rebuild the sentence around the fact.
- Overcorrection: chasing rhythm and punchy metaphors produces stilted, odd text. After the measure passes, read aloud and simplify.
- Fabrication: never invent anecdotes, statistics, quotes, names, or sources to make text feel specific.
- Mess for its own sake: don't add typos or sloppy grammar. Human doesn't mean careless.

## Limits to be honest about

- The targets come from 90 student essays (non-native English speakers) and ChatGPT-3.5 and GPT-4 essays from 2023, plus the Brown Corpus (1961). Thresholds were set on the same data, so real-world performance will be lower than the test numbers. Newer models write differently.
- Passing the profile means the text has human structural features. It does not guarantee any AI detector will pass it. Don't promise that.
- Style fixes don't repair weak content or false claims.
- How the output is used is the user's decision.
