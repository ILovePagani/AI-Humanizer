#!/usr/bin/env python3
"""Score a draft against the human-writing profile in references/human-profile.md.

Usage:
    python scripts/measure.py draft.txt
    python scripts/measure.py draft.txt --genre academic   # college essays, analysis, papers
    python scripts/measure.py draft.txt --json
    echo "text" | python scripts/measure.py -

Genres: "essay" (default, high-school-level and general prose) and "academic" (college-level
analysis). Academic prose legitimately has longer words, more abstract nouns, and connectors
like Moreover and Thus, so those three checks are skipped in academic mode.

Paragraphs are separated by blank lines or single newlines. Needs no third-party packages.
Targets come from 90 human student essays versus ChatGPT essays on the same topics
(Herbold et al. 2023) and from the Brown Corpus. They suit essay-style prose of about
150 words or more. Shorter texts (messages, captions) get the numbers but no verdict.
Exit code: 0 = pass, 1 = fails the profile, 2 = too short to judge.
"""
import json
import re
import statistics as st
import sys

# Perplexity heuristic (inline to avoid dependency)
def heuristic_perplexity(text):
    words = [w.strip(".,!?;:\"'()[]{}").lower() for w in text.split() if w.strip()]
    if not words:
        return 50.0
    very_common = {"the", "be", "to", "of", "and", "a", "in", "that", "have", "i",
                   "it", "for", "not", "on", "with", "he", "as", "you", "do", "at",
                   "this", "but", "his", "by", "from", "they", "we", "say", "her", "she",
                   "or", "an", "will", "my", "one", "all", "would", "there", "their", "what",
                   "so", "up", "out", "if", "about", "who", "get", "which", "go", "me",
                   "is", "was", "are", "been", "has", "had", "were", "am", "being"}
    common = {"when", "make", "can", "like", "time", "no", "just", "him", "know", "take",
              "people", "into", "year", "your", "good", "some", "could", "them", "see", "other",
              "than", "then", "now", "look", "only", "come", "its", "over", "think", "also",
              "back", "after", "use", "two", "how", "our", "work", "first", "well", "way",
              "even", "new", "want", "because", "any", "these", "give", "day", "most", "us",
              "said", "say", "says", "see", "saw", "seen", "think", "thought", "know", "knew", "known"}
    scores = []
    for w in words:
        if w in very_common:
            scores.append(1.0)
        elif w in common:
            scores.append(2.5)
        elif len(w) <= 3:
            scores.append(3.5)
        elif len(w) <= 6:
            scores.append(5.0)
        else:
            scores.append(7.0)
    avg_surprise = sum(scores) / len(scores)
    sentences = [s for s in text.replace('!', '.').replace('?', '.').split('.') if s.strip()]
    avg_sent_len = len(words) / max(len(sentences), 1)
    if avg_sent_len > 25:
        avg_surprise *= 0.85
    elif avg_sent_len < 8:
        avg_surprise *= 1.15
    unique_ratio = len(set(words)) / len(words)
    avg_surprise *= (1.5 - 0.5 * unique_ratio)
    return max(15.0, min(120.0, avg_surprise * 8))

def sentence_perplexities(text):
    """Return list of perplexity estimates per sentence."""
    sentences = [s.strip() for s in text.replace('!', '.').replace('?', '.').split('.') if s.strip()]
    return [heuristic_perplexity(s) for s in sentences]

ABBREV = ["Mr", "Mrs", "Ms", "Dr", "Prof", "Sr", "Jr", "St", "vs", "etc", "e.g", "i.e", "U.S", "No", "Inc", "Ltd"]
IMPORTANCE = ["important", "importance", "crucial", "essential", "significant", "significance", "vital",
              "beneficial", "valuable", "foster", "fosters", "fostering", "enhance", "enhances", "enhancing"]
CONNECTORS = ("additionally", "moreover", "furthermore", "in conclusion", "overall", "ultimately",
              "in summary", "to conclude", "in addition", "consequently", "thus", "therefore")
FORMULA_END = re.compile(r"^(in conclusion|to conclude|in summary|to sum up|overall|ultimately|in the end|all in all)\b", re.I)
TRIPLET = re.compile(r"\b(\w+(?: \w+){0,2}), (\w+(?: \w+){0,2}),? (?:and|or) (\w+(?: \w+){0,2})\b", re.I)
NOMIN = re.compile(r"\b\w{4,}(?:tion|tions|ment|ments|ance|ances|ence|ences|ity|ities|ness)\b", re.I)
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'\u2019-]*")


def split_sentences(text):
    t = text
    for a in ABBREV:
        t = t.replace(a + ".", a + "\u0001")
    parts = re.split(r"(?<=[.!?])[\"')\]]*\s+(?=[\"'(\[]?[A-Z0-9])", t)
    return [p.replace("\u0001", ".").strip() for p in parts if p.strip()]


def paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]


def metrics(text):
    paras = paragraphs(text)
    sents = []
    for p in paras:
        sents += split_sentences(p)
    wl = [[w for w in WORD.findall(s)] for s in sents]
    lens = [len(w) for w in wl if w]
    allw = [w for ws in wl for w in ws]
    n = len(allw)
    m = {"words": n, "sentences": len(lens), "paragraphs": len(paras)}
    if n == 0 or len(lens) < 2:
        return m
    mean = st.mean(lens)
    m["sent_len_mean"] = mean
    m["sent_len_cv"] = st.pstdev(lens) / mean
    m["short_sent_pct"] = 100 * sum(x <= 8 for x in lens) / len(lens)
    m["long_sent_pct"] = 100 * sum(x >= 30 for x in lens) / len(lens)
    m["avg_word_len"] = st.mean(len(w) for w in allw)
    m["importance_per1k"] = 1000 * sum(w.lower() in IMPORTANCE for w in allw) / n
    m["nominalizations_per1k"] = 1000 * len(NOMIN.findall(" ".join(sents))) / n
    m["triplets_per1k"] = 1000 * len(TRIPLET.findall(" ".join(sents))) / n
    low = [s.lower() for s in sents]
    m["connector_open_per100"] = 100 * sum(s.startswith(CONNECTORS) for s in low) / len(low)
    if len(paras) >= 3:
        pl = [len(WORD.findall(p)) for p in paras]
        m["para_len_cv"] = st.pstdev(pl) / st.mean(pl)
        m["formula_conclusion"] = bool(FORMULA_END.match(paras[-1]))

    # Perplexity / burstiness metrics
    ppls = sentence_perplexities(text)
    if ppls:
        m["ppl_mean"] = st.mean(ppls)
        m["ppl_stdev"] = st.pstdev(ppls) if len(ppls) > 1 else 0.0
        m["ppl_cv"] = m["ppl_stdev"] / m["ppl_mean"] if m["ppl_mean"] > 0 else 0.0
    return m


# name, key, test, human-readable target
CHECKS = [
    ("Sentence length varies", "sent_len_cv", lambda v: v >= 0.33, ">= 0.33 (SD / mean)"),
    ("Some very short sentences", "short_sent_pct", lambda v: v >= 3.0, ">= 3% of sentences at 8 words or fewer"),
    ("Some long sentences", "long_sent_pct", lambda v: v >= 7.0, ">= 7% of sentences at 30 words or more"),
    ("Plain words", "avg_word_len", lambda v: v <= 5.5, "<= 5.5 letters per word"),
    ("Few abstract nouns", "nominalizations_per1k", lambda v: v <= 55, "<= 55 per 1,000 words"),
    ("Few importance words", "importance_per1k", lambda v: v <= 6, "<= 6 per 1,000 words"),
    ("Few connector openers", "connector_open_per100", lambda v: v <= 10, "<= 10 per 100 sentences"),
    ("Few lists of three", "triplets_per1k", lambda v: v <= 8, "<= 8 per 1,000 words"),
    ("Uneven paragraph lengths", "para_len_cv", lambda v: v >= 0.25, ">= 0.25 (SD / mean), 3+ paragraphs"),
    ("No formula conclusion", "formula_conclusion", lambda v: v is False, "last paragraph does not open with In conclusion, Overall, etc."),
    # Perplexity / burstiness checks (detector-aligned)
    ("Perplexity burstiness", "ppl_cv", lambda v: v >= 0.15, ">= 0.15 (perplexity CV across sentences)"),
    ("Perplexity in range", "ppl_mean", lambda v: 20 <= v <= 80, "20-80 (mean perplexity, not too low/high)"),
]
MIN_WORDS = 150
PASS_AT = 0.6  # share of applicable checks that must pass
ACADEMIC_SKIP = {"avg_word_len", "nominalizations_per1k", "connector_open_per100"}
ACADEMIC_OVERRIDE = {"short_sent_pct": (lambda v: v >= 2.0, ">= 2% of sentences at 8 words or fewer")}


def evaluate(text, genre="essay"):
    m = metrics(text)
    rows = []
    for name, key, test, target in CHECKS:
        if genre == "academic":
            if key in ACADEMIC_SKIP:
                continue
            if key in ACADEMIC_OVERRIDE:
                test, target = ACADEMIC_OVERRIDE[key]
        if key in m:
            rows.append((name, key, m[key], target, bool(test(m[key]))))
    passed = sum(r[4] for r in rows)
    verdict = None
    if m["words"] >= MIN_WORDS and rows:
        verdict = passed / len(rows) >= PASS_AT
    return m, rows, passed, verdict


def main():
    argv = sys.argv[1:]
    genre = "essay"
    if "--genre" in argv:
        i = argv.index("--genre")
        genre = argv[i + 1] if i + 1 < len(argv) else "essay"
        del argv[i:i + 2]
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1 or genre not in ("essay", "academic"):
        sys.exit(__doc__)
    text = sys.stdin.read() if args[0] == "-" else open(args[0], encoding="utf-8").read()
    m, rows, passed, verdict = evaluate(text, genre)
    if "--json" in sys.argv:
        print(json.dumps({"metrics": m, "checks": [{"check": r[0], "value": r[2], "target": r[3], "pass": r[4]} for r in rows],
                          "passed": passed, "of": len(rows), "verdict": verdict}, default=str, indent=2))
    else:
        print(f"{m['words']} words, {m['sentences']} sentences, {m['paragraphs']} paragraphs (genre: {genre})")
        for name, key, val, target, ok in rows:
            v = f"{val:.2f}" if isinstance(val, float) else str(val)
            print(f"  [{'ok' if ok else 'FIX'}] {name}: {v} (target {target})")
        if verdict is None:
            print(f"Too short to judge (under {MIN_WORDS} words). Use the numbers as hints only.")
        else:
            print(f"{passed} of {len(rows)} checks passed. {'PASS' if verdict else 'FAILS the human profile'}")
    sys.exit(2 if verdict is None else (0 if verdict else 1))


if __name__ == "__main__":
    main()
