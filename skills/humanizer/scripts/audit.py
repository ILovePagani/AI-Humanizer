#!/usr/bin/env python3
"""Flag surface patterns from Wikipedia's "Signs of AI writing" page.

Usage:
    python scripts/audit.py draft.txt
    python scripts/audit.py draft.txt --genre academic   # college and exam analysis
    echo "some text" | python scripts/audit.py -

In academic mode three categories are not flagged, because high-scoring human essays use
them: trailing -ing analysis, connectors like Moreover, and a closing summary.

Prints one line per hit as: line number, category, matched text.
Exit code is 1 if anything was flagged, 0 if clean. This only catches surface
patterns. Generic filler, vague authorities and fake analysis still need a
human read.
"""
import json
import re
import sys
from pathlib import Path

def _load_vocab():
    p = Path(__file__).resolve().parent.parent / "config" / "vocab.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}

_VOCAB = _load_vocab()

HARD_WORDS = _VOCAB.get("hard_words", [

    "delve", "delves", "delving", "tapestry", "testament", "pivotal", "crucial",
    "intricate", "intricacies", "meticulous", "meticulously", "vibrant",
    "garner", "garnered", "interplay", "foster", "fosters", "fostering",
    "enhance", "enhances", "enhancing", "showcase", "showcases", "showcasing",
    "underscore", "underscores", "underscoring", "emphasizing", "enduring",
    "bolstered", "boasts", "nestled", "groundbreaking", "renowned",
    "breathtaking", "indelible", "profound",
])
SOFT_WORDS = _VOCAB.get("soft_words", ["key", "landscape", "highlight", "highlights", "highlighting",
              "valuable", "rich", "stunning", "seamless", "seamlessly"])

PHRASES = [(p, c) for p, c in _VOCAB.get("phrases", [])] or [
    (r"\bstands? as\b|\bserves? as\b", "avoids plain 'is'"),
    (r"\b(is|are|was) a (testament|reminder)\b", "significance claim"),
    (r"\b(vital|crucial|pivotal|significant|key) (role|moment)\b", "significance claim"),
    (r"\bunderscores? (its|the|their)\b|\bhighlights? (its|the|their)\b", "significance claim"),
    (r"\bbroader (movement|trend|context|history)\b|\bevolving landscape\b", "significance claim"),
    (r"\b(rich|diverse) (cultural )?(heritage|tapestry|array)\b", "promotional"),
    (r"\bin the heart of\b|\bcommitment to\b|\bnatural beauty\b", "promotional"),
    (r"\bnot only\b.{0,80}\bbut\b", "negative parallelism"),
    (r"\b(it'?s|it is|this is|that'?s|that is|isn'?t|is not|wasn'?t) (not )?just\b", "negative parallelism"),
    (r"\bnot (a|an|the)? ?\w+( \w+)?, but\b", "negative parallelism"),
    (r"\bno \w+, no \w+, (just|only)\b", "negative parallelism"),
    (r",\s+(highlighting|underscoring|emphasizing|showcasing|reflecting|symbolizing|"
     r"contributing|fostering|ensuring|cultivating|demonstrating|illustrating|"
     r"encompassing|enhancing)\b", "trailing -ing commentary"),
    (r"\bdespite (its|these|the|their)\b.{0,80}\b(challenges|faces)\b", "formula conclusion"),
    (r"\bfaces (several|numerous|many) challenges\b", "formula conclusion"),
    (r"\b(industry reports|observers have|experts (argue|say|agree)|some critics|several (sources|publications))\b",
     "vague attribution"),
    (r"^\s*(additionally|moreover|furthermore),", "AI connector"),
    (r"\bin (summary|conclusion)\b|^\s*overall,", "closing summary"),
    (r"\bi hope this\b|\bcertainly!|\bof course!|you'?re absolutely right|\blet me know\b|"
     r"\bwould you like\b|\bhere is a\b|\bhere'?s a\b|\bis there anything else\b", "chatbot leftover"),
    (r"\bas of my last\b|\bknowledge (cutoff|update)\b|\bnot widely (documented|available)\b|"
     r"\bbased on (the )?available (information|sources)\b|\bkeeps? (a )?(low profile|personal details private)\b",
     "disclaimer or speculation"),
    (r"\[[A-Z][^\]]{2,60}\]|\b20\d\d-XX-XX\b|\bINSERT_|\bPASTE_", "placeholder"),
    (r"\b(active|strong) (social media|digital) presence\b|\bindependent coverage\b|"
     r"\bfeatured in\b.{0,60}\band other\b", "notability padding"),
]

EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B06\u2705\u274C]")


ACADEMIC_SKIP = set(_VOCAB.get("academic_skip_categories", ["trailing -ing commentary", "AI connector", "closing summary"]))


def audit(text, genre="essay"):
    hits = []
    hard = re.compile(r"\b(" + "|".join(HARD_WORDS) + r")\b", re.I)
    soft = re.compile(r"\b(" + "|".join(SOFT_WORDS) + r")\b", re.I)
    compiled = [(re.compile(p, re.I), c) for p, c in PHRASES]
    for n, line in enumerate(text.splitlines(), 1):
        for m in hard.finditer(line):
            hits.append((n, "AI vocabulary", m.group(0)))
        for m in soft.finditer(line):
            hits.append((n, "soft word, check context", m.group(0)))
        for rx, cat in compiled:
            for m in rx.finditer(line):
                hits.append((n, cat, m.group(0)))
        for ch in ("\u2014",):
            if ch in line:
                hits.append((n, "em dash", line.strip()[:60]))
        if "\u2013" in line:
            hits.append((n, "en dash used as punctuation", line.strip()[:60]))
        if re.search("[\u201c\u201d\u2018\u2019]", line):
            hits.append((n, "curly quote or apostrophe", line.strip()[:60]))
        if EMOJI.search(line):
            hits.append((n, "emoji", EMOJI.search(line).group(0)))
        if re.search(r"\*\*[^*]+\*\*", line):
            hits.append((n, "boldface", re.search(r"\*\*[^*]+\*\*", line).group(0)))
        if re.match(r"^\s*(?:[-*\u2022]|\d+\.)\s+\*\*[^*]+\*\*\s*:?", line):
            hits.append((n, "inline-header list item", line.strip()[:60]))
        if re.match(r"^\s*-{3,}\s*$", line):
            hits.append((n, "horizontal rule", line.strip()))
        if re.match(r"^\s*subject:", line, re.I):
            hits.append((n, "subject line, fine only in an email", line.strip()[:60]))
        h = re.match(r"^\s*#{1,6}\s+(.*)$", line)
        if h:
            words = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]*", h.group(1)) if len(w) > 3]
            if len(words) >= 3 and sum(w[0].isupper() for w in words) / len(words) > 0.8:
                hits.append((n, "title case heading", h.group(1)))
    # rule of three: "A, B, and C" with short items
    for n, line in enumerate(text.splitlines(), 1):
        for m in re.finditer(r"\b(\w+(?: \w+){0,2}), (\w+(?: \w+){0,2}),? (?:and|or) (\w+(?: \w+){0,2})\b", line):
            hits.append((n, "possible triplet, keep only if the count is real", m.group(0)))
    if genre == "academic":
        hits = [h for h in hits if h[1] not in ACADEMIC_SKIP]
    return hits


def main():
    argv = sys.argv[1:]
    genre = "essay"
    if "--genre" in argv:
        i = argv.index("--genre")
        genre = argv[i + 1] if i + 1 < len(argv) else "essay"
        del argv[i:i + 2]
    if len(argv) != 1 or genre not in ("essay", "academic"):
        sys.exit(__doc__)
    src = argv[0]
    text = sys.stdin.read() if src == "-" else open(src, encoding="utf-8").read()
    hits = audit(text, genre)
    for n, cat, snippet in hits:
        print(f"line {n}: [{cat}] {snippet}")
    print(f"{len(hits)} flag(s)." if hits else "No flags.")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
