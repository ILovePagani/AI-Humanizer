#!/usr/bin/env python3
"""Mechanical faithfulness gate: facts in the input must survive the rewrite.

Checks numbers, quoted spans, capitalized names, and overall length.
This is a floor, not a full meaning check; a human read is still required.
The website JS port implements the same rules (see web/js/faithfulness.js).
"""
import re

NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?\s*(?:%|percent)?", re.I)
QUOTE_RE = re.compile(r"“([^”]{3,})”|\"([^\"]{3,})\"")
NAME_RE = re.compile(r"\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+\b")
WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’\-]*")


def _norm_number(s):
    return re.sub(r"\s+", "", s.replace(",", "")).lower()


def _norm(s):
    return re.sub(r"\s+", " ", s.strip().lower().replace("’", "'").replace("“", '"').replace("”", '"'))


def extract_numbers(text):
    return {_norm_number(m.group(0)) for m in NUMBER_RE.finditer(text)}


def extract_quotes(text):
    out = set()
    for m in QUOTE_RE.finditer(text):
        span = m.group(1) or m.group(2) or ""
        if len(span.strip()) >= 3:
            out.add(_norm(span))
    return out


def extract_names(text):
    # Multi-word capitalized sequences, excluding sentence-initial words that
    # are just the first word of a sentence (heuristic: preceded by .!? or start).
    names = set()
    for m in NAME_RE.finditer(text):
        start = m.start()
        before = text[:start].rstrip()
        if start == 0 or before.endswith((".", "!", "?")):
            # Still keep it if the second word is capitalized and not a common opener;
            # multiword sequences at sentence start are usually names.
            pass
        names.add(_norm(m.group(0)))
    return names


def check_faithfulness(source, output):
    src_words = len(WORD_RE.findall(source))
    out_words = len(WORD_RE.findall(output))
    ratio = (out_words / src_words) if src_words else 0.0
    missing_numbers = sorted(extract_numbers(source) - extract_numbers(output))
    out_norm = _norm(output)
    missing_quotes = sorted(q for q in extract_quotes(source) if q not in out_norm)
    missing_names = sorted(n for n in extract_names(source) if n not in out_norm)
    length_ok = True
    if src_words >= 150:
        length_ok = 0.6 <= ratio <= 1.4
    ok = not missing_numbers and not missing_quotes and not missing_names and length_ok
    warnings = []
    if missing_numbers:
        warnings.append(f"missing numbers: {', '.join(missing_numbers)}")
    if missing_quotes:
        warnings.append(f"missing quoted spans ({len(missing_quotes)})")
    if missing_names:
        warnings.append(f"missing names: {', '.join(missing_names)}")
    if not length_ok:
        warnings.append(f"length ratio {ratio:.2f} outside 0.60-1.40")
    return {
        "ok": ok,
        "missing_numbers": missing_numbers,
        "missing_quotes": missing_quotes,
        "missing_names": missing_names,
        "length_ratio": round(ratio, 3),
        "warnings": warnings,
    }
