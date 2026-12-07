# Human-writing profile

What `scripts/measure.py` checks, and where the targets come from.

## Sources

- Herbold et al., "AI, write an essay for me: A large-scale comparison of human-written versus ChatGPT-generated essays" (Scientific Reports, 2023). Replication data: github.com/sherbold/chatgpt-student-essay-study. 90 argumentative essays by German high-school students (non-native English speakers) paired with ChatGPT-3.5 and GPT-4 essays on the same 90 topics. GPT-4 title lines were removed before measuring.
- Brown Corpus (1961 US published prose, via NLTK): 80 academic papers, 75 literary essays, 27 editorials, about 2,000 words each. Shows how much range adult writers have.
- Ten Ivy-bound college application essays (collegeboundreview.com, 2018). Read closely, not measured.

## Measured differences (student essays vs GPT-4)

| Measure | Student | GPT-4 | Brown essays | Brown academic |
|---|---|---|---|---|
| Mean sentence length (words) | 20.2 | 19.6 | 22.2 | 21.8 |
| Sentence-length spread (SD / mean) | 0.36 | 0.26 | 0.54 | 0.54 |
| Sentences of 8 words or fewer | 4.0% | 1.0% | 12.3% | 12.1% |
| Sentences of 30 words or more | 13.0% | 4.6% | 23.9% | 23.1% |
| Average word length (letters) | 5.07 | 5.90 | 4.76 | 4.99 |
| Importance words per 1,000 words | 3.4 | 12.8 | not measured | not measured |
| First-person words per 1,000 | 11.1 | 4.9 | 15.4 | 6.6 |
| Hedge phrases per 1,000 | 1.85 | 0.00 | 1.45 | 1.02 |
| Connector openers per 100 sentences | 6.3 | 17.3 | 0.3 | 0.6 |
| Essays with a formula conclusion | 60% | 92% | n/a | n/a |
| Paragraph-length spread (SD / mean) | 0.32 | 0.16 | n/a | n/a |
| Lists of three per 1,000 words | 4.9 | 14.6 | 4.4 | 3.9 |
| Numbers per 1,000 words | 0.8 | 0.1 | 3.9 | 14.9 |

Importance words: important, crucial, essential, significant, vital, beneficial, valuable, foster, enhance.

Not differences: em dash use (nearly absent in both groups) and "not only X but Y" (no meaningful gap).

## The ten checks in measure.py

| Check | Pass condition |
|---|---|
| Sentence length varies | SD / mean of sentence length is 0.33 or more |
| Some very short sentences | 3% or more of sentences have 8 words or fewer |
| Some long sentences | 7% or more have 30 words or more |
| Plain words | average word length is 5.5 letters or less |
| Few abstract nouns | 55 or fewer words ending in -tion, -ment, -ance, -ence, -ity, -ness per 1,000 words |
| Few importance words | 6 or fewer per 1,000 words |
| Few connector openers | 10 or fewer per 100 sentences |
| Few lists of three | 8 or fewer per 1,000 words |
| Uneven paragraph lengths | SD / mean of paragraph length is 0.25 or more (3+ paragraphs) |
| No formula conclusion | last paragraph does not open with In conclusion, To conclude, Overall, Ultimately, and similar |

A text passes with 60% or more of the applicable checks. Texts under 150 words get the numbers but no verdict.

## Validation

Thresholds were set from the group means of the same 90 essays, so these numbers are optimistic.

| Group | Mean checks passed (of 10) | Share passing the verdict |
|---|---|---|
| Student essays | 6.4 | 74% |
| ChatGPT-3.5 | 2.8 | 2% |
| GPT-4 | 1.7 | 0% |

Separation between student and GPT-4 essays (AUC) was 0.99, and the result held on both halves of the topics. A rebuilt GPT-4 essay went from 2 of 10 checks to 10 of 10 with no new facts added.

## What the close reading of the college essays adds

These can't be scored by a script, so they live in the writing rules:

- Openings begin inside a moment, a personal claim, or a quoted question. None opens with a statement about society.
- Specifics are particular to the writer: counts, names, foreign words, objects.
- Rhythm swings between very long sentences and one-line beats.
- Key words repeat on purpose (anaphora, a recurring noun).
- Structure follows the content (a tutorial, a set of fortunes), not a five-paragraph template.
- Endings often call back to an early image.
- Writers admit what they don't know, and use humor or a mismatch of register.
- Human essays still contain flagged words, triplets, and "not only X but also Y." One pattern proves nothing. Density does.

## Caveats

- These thresholds come from high-school students and general adult prose. College-level analysis has its own norms (about 30 words per sentence, longer words, connectors like Moreover and Thus). Use `--genre academic` and see `college-writing.md`.
- Student writers here are non-native English speakers, and teachers rated their essays lower than ChatGPT's. Don't copy their errors.
- ChatGPT essays are from 2023 with a plain 200-word prompt. Newer models differ.
- Brown is 65 years old. It shows range, not current style.
- No single feature identifies AI text. This profile is about writing quality and structure, and it makes no promise about any detector.
