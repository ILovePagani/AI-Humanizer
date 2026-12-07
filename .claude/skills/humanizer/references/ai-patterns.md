# AI writing patterns: full catalog

Source: Wikipedia, "Signs of AI writing" (WikiProject AI Cleanup), read 3 December 2026. The page says its list is descriptive, not a ban, and that these are signs of a possible problem. Use this file for the audit step in SKILL.md.

Contents: content patterns, language patterns, style patterns, chatbot leftovers, word lists by model era, fixes.

## Content patterns

1. Inflated significance and legacy. The text claims some detail represents or contributes to a bigger trend. Watch for: stands as, serves as, is a testament, is a reminder, a vital/crucial/pivotal/key role or moment, underscores/highlights its importance, reflects broader, symbolizing its enduring, contributing to the, setting the stage for, marking/shaping the, represents a shift, key turning point, evolving landscape, focal point, indelible mark, deeply rooted. It shows up even on mundane subjects (place-name etymology, population figures). With animals and plants it overplays ecosystem links and conservation status.
   Fix: state the fact, delete the claim of importance.

2. Notability padding and over-attribution. Lists of outlets that covered a subject ("featured in...," "cited in...," "independent coverage," "active social media presence"), often without saying what the coverage said. Also naming a source for trivial or uncontroversial facts.
   Fix: say what happened. Cite a source only where a reader would need one.

3. Superficial analysis. A present-participle phrase tacked on the end of a sentence: highlighting, underscoring, emphasizing, ensuring, reflecting, symbolizing, contributing to, cultivating, fostering, encompassing, showcasing, demonstrating. Often paired with "valuable insights" or "align/resonate with."
   Fix: end the sentence at the fact.

4. Promotional language. Boasts a, vibrant, rich, profound, enhancing, showcasing, exemplifies, commitment to, natural beauty, nestled, in the heart of, groundbreaking, renowned, featuring, diverse array, breathtaking, scenic, clean and modern. Reads like a TV ad or a travel guide. Press-release tone when writing about people or companies ("emphasized the company's commitment to...").
   Fix: describe what it is and does, with numbers where possible.

5. Vague attribution and exaggerated sourcing. "Industry reports," "observers have cited," "experts argue," "some critics argue," "several publications" when one source exists, "such as" before an exhaustive-sounding list that isn't.
   Fix: name the source or cut the claim.

6. Formula conclusions. "Despite its X, Y faces several challenges... Despite these challenges, Y continues to thrive." Sections called "Challenges and Legacy" or "Future Outlook." Ends on a vaguely positive note or speculates about future initiatives.
   Fix: end when the content ends.

7. Titles treated as proper nouns. Opening a piece by defining its own title as a thing ("The 'List of X' is a curated compilation of...").

8. Fabrications. Hallucinated shortcuts, sources, citations. Never write these.

## Language patterns

1. AI vocabulary. Heavy density is among the strongest tells, and these words cluster. See the era lists below. One or two in a long text can be coincidence.

2. Avoiding "is" and "are." Using serves as / stands as / marks / represents / boasts / features / offers where "is" or "has" works. Also longer constructions like "ventured into politics as a candidate" for "was a candidate." AI copyedits do this to plain text.
   Fix: use is, are, has.

3. Negative parallelism.
   - Not only X but Y. / It's not just X, it's Y. / not just X, but also Y.
   - Not X, but Y. / It's not X, it's Y. / no X, no Y, just Z.
   - Across sentences: "X. However, Y took a path that intertwined both A and B."
   Fix: state Y directly.

4. Rule of three. Adjective, adjective, adjective. Phrase, phrase, and phrase. Used to make shallow analysis look thorough.
   Fix: use the real count.

5. Elegant variation. Swapping synonyms for one subject (the protagonist, the key player, the eponymous figure) to dodge repetition.
   Fix: repeat the name or the plain noun.

6. Sentence openers like "Additionally," and "Moreover," used as glue.

## Style patterns

1. Title Case In Section Headings. Use sentence case.
2. Overuse of boldface, especially mechanical emphasis on key terms.
3. Inline-header vertical lists. A list where each item starts with a bold header, then a colon, then a description. Also fake bullets typed as characters.
4. Emoji in headings or bullets.
5. Overuse of em dashes, especially in place of commas, parentheses, colons, or hyphens, and in punched-up sales-style clauses. Most useful as a signal when combined with others.
6. Small tables that would work as a sentence.
7. Curly quotation marks and apostrophes, used inconsistently. (The page notes curly quotes alone prove nothing, and that Claude and Gemini models usually don't use them. Use straight ones anyway.)
8. A "Subject:" line at the top of text that isn't an email.
9. Skipped heading levels and horizontal rules before every heading.

## Chatbot leftovers

1. Talking to the user: I hope this helps, Of course!, Certainly!, You're absolutely right!, Would you like..., is there anything else, let me know, more detailed breakdown, here is a...
2. Knowledge-cutoff and gap disclaimers: as of [date], up to my last training update, specific details are limited/scarce, not widely documented, in the provided sources, based on available information. Also speculating that a person "keeps a low profile" or "keeps personal details private."
3. Placeholders left in: [Entertainer's Name], 2025-XX-XX, PASTE_URL_HERE, INSERT_SOURCE.
4. Output that cuts off mid-sentence.
5. Markdown syntax pasted where it doesn't render.

## Word lists by model era

These are from the Wikipedia page and are rough, not hard cutoffs. The page notes "delve" peaked in 2023 to early 2024 and dropped sharply in 2025.

- 2023 to mid-2024 (GPT-4 era): Additionally, boasts, bolstered, crucial, delve, emphasizing, enduring, garner, intricate/intricacies, interplay, key, landscape, meticulous/meticulously, pivotal, underscore, tapestry, testament, valuable, vibrant.
- Mid-2024 to mid-2025 (GPT-4o era): align with, bolstered, crucial, emphasizing, enhance, enduring, fostering, highlighting, pivotal, showcasing, underscore, vibrant.
- Mid-2025 onward (GPT-5 era): emphasizing, enhance, highlighting, showcasing, plus the notability and media-coverage phrasing in content pattern 2.

Newer models tend to be subtly positive rather than blatantly promotional, so a clean word list isn't enough. Check the content patterns too.

## Fix recipes

- Filler claim of importance: delete it, or replace with the concrete fact that made it seem important.
- "-ing" tail: put a period before it and see if the sentence still earns its place. Usually it doesn't.
- "Not just X, it's Y": write "It's Y," then check that Y is a real fact.
- Triplet: ask which item is real and keep that one, or keep the true number.
- Synonym rotation: use the same noun again.
- Brochure adjectives: swap for a measurable detail (size, price, date, count, location).
- Vague source: name it or drop it.
- Closing summary: delete the last sentence and see if anything is lost.
