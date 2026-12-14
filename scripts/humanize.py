#!/usr/bin/env python3
"""
Programmatic humanizer — runs the skill workflow on text input.
Used by eval scripts, CLI, and future web backend.

Usage:
    python scripts/humanize.py input.txt [--genre general] [--intensity standard] [--json]
    echo "text" | python scripts/humanize.py -
"""
import os
import sys
import json
import re
import statistics as st
from pathlib import Path

# Add skill scripts to path
SKILL_DIR = Path(__file__).parent.parent / "skills" / "humanizer"
sys.path.insert(0, str(SKILL_DIR / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from faithfulness import check_faithfulness, check_unflagged_preserved  # noqa: E402

from measure import evaluate as measure_evaluate, CHECKS, MIN_WORDS, PASS_AT, ACADEMIC_SKIP, ACADEMIC_OVERRIDE
from audit import audit as audit_text, ACADEMIC_SKIP as AUDIT_ACADEMIC_SKIP

# Import the writing rules / patterns from references
AI_PATTERNS_FILE = SKILL_DIR / "references" / "ai-patterns.md"
HUMAN_PROFILE_FILE = SKILL_DIR / "references" / "human-profile.md"
COLLEGE_WRITING_FILE = SKILL_DIR / "references" / "college-writing.md"


# --- Core rewriting logic (simplified version of skill workflow) ---

ABBREV = ["Mr", "Mrs", "Ms", "Dr", "Prof", "Sr", "Jr", "St", "vs", "etc", "e.g", "i.e", "U.S", "No", "Inc", "Ltd"]
IMPORTANCE = ["important", "importance", "crucial", "essential", "significant", "significance", "vital",
              "beneficial", "valuable", "foster", "fosters", "fostering", "enhance", "enhances", "enhancing"]
CONNECTORS = ("additionally", "moreover", "furthermore", "in conclusion", "overall", "ultimately",
              "in summary", "to conclude", "in addition", "consequently", "thus", "therefore")
FORMULA_END = re.compile(r"^(in conclusion|to conclude|in summary|to sum up|overall|ultimately|in the end|all in all)\b", re.I)
TRIPLET = re.compile(r"\b(\w+(?: \w+){0,2}), (\w+(?: \w+){0,2}),? (?:and|or) (\w+(?: \w+){0,2})\b", re.I)
NOMIN = re.compile(r"\b\w{4,}(?:tion|tions|ment|ments|ance|ances|ence|ences|ity|ities|ness)\b", re.I)
WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’-]*")

HARD_WORDS = [
    "delve", "delves", "delving", "tapestry", "testament", "pivotal", "crucial",
    "intricate", "intricacies", "meticulous", "meticulously", "vibrant",
    "garner", "garnered", "interplay", "foster", "fosters", "fostering",
    "enhance", "enhances", "enhancing", "showcase", "showcases", "showcasing",
    "underscore", "underscores", "underscoring", "emphasizing", "enduring",
    "bolstered", "boasts", "nestled", "groundbreaking", "renowned",
    "breathtaking", "indelible", "profound",
]
SOFT_WORDS = ["key", "landscape", "highlight", "highlights", "highlighting",
              "valuable", "rich", "stunning", "seamless", "seamlessly"]

PHRASE_FIXES = [
    (re.compile(r"\bstands? as\b", re.I), "is"),
    (re.compile(r"\bserves? as\b", re.I), "is"),
    (re.compile(r"\bis a (testament|reminder)\b", re.I), r"reminds us that"),
    (re.compile(r"\b(vital|crucial|pivotal|significant|key) (role|moment)\b", re.I), r"\2"),
    (re.compile(r"\bunderscores? (its|the|their)\b", re.I), ""),
    (re.compile(r"\bhighlights? (its|the|their)\b", re.I), ""),
    (re.compile(r"\bbroader (movement|trend|context|history)\b", re.I), ""),
    (re.compile(r"\bevolving landscape\b", re.I), "changing"),
    (re.compile(r"\b(rich|diverse) (cultural )?(heritage|tapestry|array)\b", re.I), r"\3"),
    (re.compile(r"\bin the heart of\b", re.I), "in"),
    (re.compile(r"\bcommitment to\b", re.I), "work on"),
    (re.compile(r"\bnatural beauty\b", re.I), "beauty"),
    (re.compile(r"\bnot only\b.{0,80}\bbut\b", re.I), lambda m: m.group(0).replace("not only", "").replace("but", "")),
    (re.compile(r"\b(it'?s|it is|this is|that'?s|that is|isn'?t|is not|wasn'?t) (not )?just\b", re.I), "it is"),
    (re.compile(r",\s+(highlighting|underscoring|emphasizing|showcasing|reflecting|symbolizing|"
                r"contributing|fostering|ensuring|cultivating|demonstrating|illustrating|"
                r"encompassing|enhancing)\b", re.I), "."),
    (re.compile(r"\bdespite (its|these|the|their)\b.{0,80}\b(challenges|faces)\b", re.I), ""),
    (re.compile(r"\bfaces (several|numerous|many) challenges\b", re.I), ""),
    (re.compile(r"\b(industry reports|observers have|experts (argue|say|agree)|some critics|several (sources|publications))\b", re.I), "sources say"),
    (re.compile(r"^\s*(additionally|moreover|furthermore),", re.I), ""),
    (re.compile(r"\bin (summary|conclusion)\b", re.I), ""),
    (re.compile(r"^\s*overall,", re.I), ""),
]

def split_sentences(text):
    t = text
    for a in ABBREV:
        t = t.replace(a + ".", a + "\u0001")
    parts = re.split(r"(?<=[.!?])[\"')\]]*\s+(?=[\"'(\[]?[A-Z0-9])", t)
    return [p.replace("\u0001", ".").strip() for p in parts if p.strip()]

def paragraphs(text):
    return [p.strip() for p in re.split(r"\n\s*\n|\n", text) if p.strip()]

def apply_language_fixes(text):
    """Apply SKILL.md language rules: plain words, no AI vocab, no negative parallelism, etc."""
    result = text

    # Fix phrase patterns
    for pattern, replacement in PHRASE_FIXES:
        if callable(replacement):
            result = pattern.sub(replacement, result)
        else:
            result = pattern.sub(replacement, result)

    # Replace hard AI words with plain alternatives
    hard_replacements = {
        "delve": "go into", "delves": "goes into", "delving": "going into",
        "tapestry": "mix", "testament": "proof", "pivotal": "key",
        "crucial": "key", "intricate": "complex", "intricacies": "details",
        "meticulous": "careful", "meticulously": "carefully", "vibrant": "lively",
        "garner": "get", "garnered": "got", "interplay": "interaction",
        "foster": "help", "fosters": "helps", "fostering": "helping",
        "enhance": "improve", "enhances": "improves", "enhancing": "improving",
        "showcase": "show", "showcases": "shows", "showcasing": "showing",
        "underscore": "stress", "underscores": "stresses", "underscoring": "stressing",
        "emphasizing": "stressing", "enduring": "lasting",
        "bolstered": "strengthened", "boasts": "has",
        "nestled": "sits", "groundbreaking": "new", "renowned": "known",
        "breathtaking": "striking", "indelible": "lasting", "profound": "deep",
    }
    for word, repl in hard_replacements.items():
        result = re.sub(rf"\b{word}\b", repl, result, flags=re.I)
        result = re.sub(rf"\b{word.capitalize()}\b", repl.capitalize(), result)

    # Soften soft words (flag but don't auto-replace)
    # Replace importance words with facts (simplified: just remove)
    for word in IMPORTANCE:
        result = re.sub(rf"\b{word}\b", "", result, flags=re.I)

    # Fix negative parallelism: "not only X but Y" -> "Y"
    result = re.sub(r"\bnot only\b.{0,80}\bbut\b", "", result, flags=re.I)
    result = re.sub(r"\b(it'?s|it is|this is|that'?s|that is|isn'?t|is not|wasn'?t) (not )?just\b", "it is", result, flags=re.I)

    # Fix trailing -ing: cut at comma before -ing
    result = re.sub(r",\s+(highlighting|underscoring|emphasizing|showcasing|reflecting|symbolizing|"
                    r"contributing|fostering|ensuring|cultivating|demonstrating|illustrating|"
                    r"encompassing|enhancing)\b", ".", result, flags=re.I)

    # Fix formula conclusions
    result = re.sub(r"\bdespite (its|these|the|their)\b.{0,80}\b(challenges|faces)\b", "", result, flags=re.I)
    result = re.sub(r"\bfaces (several|numerous|many) challenges\b", "", result, flags=re.I)

    # Fix vague attribution
    result = re.sub(r"\b(industry reports|observers have|experts (argue|say|agree)|some critics|several (sources|publications))\b", "research shows", result, flags=re.I)

    # Fix connector openers
    result = re.sub(r"^\s*(additionally|moreover|furthermore),", "", result, flags=re.I | re.M)
    result = re.sub(r"\bin (summary|conclusion)\b", "", result, flags=re.I)
    result = re.sub(r"^\s*overall,", "", result, flags=re.I | re.M)
    # Fix sentence-starting connectors (But, And, Yet, So at start)
    result = re.sub(r"^\s*(but|and|yet|so),?\s+", "", result, flags=re.I | re.M)

    # Fix chatbot leftovers
    result = re.sub(r"\bi hope this\b|\bcertainly!\b|\bof course!\b|\byou'?re absolutely right\b|\blet me know\b|\bwould you like\b|\bhere is a\b|\bhere'?s a\b|\bis there anything else\b", "", result, flags=re.I)

    # Fix disclaimers
    result = re.sub(r"\bas of my last\b|\bknowledge (cutoff|update)\b|\bnot widely (documented|available)\b|\bbased on (the )?available (information|sources)\b|\bkeeps? (a )?(low profile|personal details private)\b", "", result, flags=re.I)

    # Fix placeholders
    result = re.sub(r"\[[A-Z][^\]]{2,60}\]|\b20\d\d-XX-XX\b|\bINSERT_|\bPASTE_", "", result)

    # Fix notability padding
    result = re.sub(r"\b(active|strong) (social media|digital) presence\b|\bindependent coverage\b|\bfeatured in\b.{0,60}\band other\b", "", result, flags=re.I)

    # Fix em dashes -> commas/periods
    result = result.replace("—", ", ").replace("–", "-")

    # Fix curly quotes
    result = result.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")

    # Clean up repetitive "it is true that..." patterns
    result = re.sub(r"(it is true that this is the case and that was what happened and )+", "it is true. ", result, flags=re.I)
    result = re.sub(r"(and it is true and that is the case and this is what happened\.?\s*)+", "", result, flags=re.I)

    # Clean up double spaces, empty sentences (preserve paragraph breaks)
    result = re.sub(r"[ \t]+", " ", result)  # Only collapse horizontal whitespace
    result = re.sub(r"\n{3,}", "\n\n", result)  # Collapse excessive newlines but keep paragraphs
    result = re.sub(r"\.\s*\.", ".", result)
    result = re.sub(r"\s+([.,!?])", r"\1", result)

    return result.strip()







MAX_WORDS = 3000


PROMPT_VERSION = "rewrite-v2"


def _load_prompts(version="rewrite-v2"):
    """Load a prompt version file: main system text plus named strength blocks."""
    p = SKILL_DIR / "prompts" / f"{version}.md"
    if not p.exists():
        p = SKILL_DIR / "prompts" / "rewrite-v2.md"
    raw = p.read_text(encoding="utf-8")
    after_system = raw.split("System prompt:", 1)[1]
    main = after_system.split("User message format:", 1)[0].strip()
    strengths = {}
    for name in ("Light", "Standard", "Deep"):
        marker = f"{name}: "
        start = after_system.find(marker)
        if start >= 0:
            start += len(marker)
            end = after_system.find("\n", start)
            strengths[name.lower()] = after_system[start:end if end >= 0 else len(after_system)].strip()
    return {"main": main, "strengths": strengths, "version": version}


def _system_for(strength, chunked=False, version="rewrite-v2"):
    prompts = _load_prompts(version=version)
    parts = [prompts["main"]]
    block = prompts["strengths"].get(strength)
    if block:
        parts.append(block)
    if chunked:
        parts.append(
            "Chunk rules: rewrite only the chunk in front of you. Never refer to other chunks, "
            "never add transitions into or out of the chunk, and never open with \"Continuing\"."
        )
    return "\n\n".join(parts)


def _score_candidate(source, candidate, genre):
    m, rows, passed, verdict = measure_evaluate(candidate, genre)
    hits = audit_text(candidate, genre)
    faith = check_faithfulness(source, candidate)
    rate = passed / len(rows) if rows else 0
    return (1 if faith["ok"] else 0, rate, -len(hits)), {
        "metrics": m, "passed": passed, "of": len(rows), "verdict": verdict,
        "audit_flags": hits, "faithfulness": faith, "checks": rows,
    }


def humanize_llm(text, genre="essay", client=None, prompt_version="rewrite-v2"):
    """LLM rewrite with at most one repair call. Returns result dict.

    client: an LLMClient (or any object with .rewrite(system, user) -> str
    and optionally .calls_made, .provider, .model). Never adds content the
    model did not produce; mechanical code only scores and selects.
    """
    if client is None:
        raise ValueError("humanize_llm requires a client with .rewrite(system, user)")
    words = len(WORD.findall(text))
    if words > MAX_WORDS:
        raise ValueError(f"text is {words} words; v1 limit is {MAX_WORDS}. Split it by section and run each part.")
    system = _system_for("standard", version=prompt_version)
    focus = "academic" if genre in ("academic", "exam") else "general"
    user = f"Rewrite the following {focus} text. Output only the rewritten text.\n\n---\n{text}\n---"
    _calls_start = getattr(client, "calls_made", 0)
    candidate = client.rewrite(system, user)
    score, info = _score_candidate(text, candidate, genre)
    calls = 1
    if info["verdict"] is not True or info["audit_flags"] or not info["faithfulness"]["ok"]:
        failures = []
        if info["verdict"] is False:
            failures.append("human-profile measure checks failing")
            for (_name, _key, _val, _target, _ok) in info.get("checks", []):
                if not _ok:
                    failures.append(f"measure check failed: {_name} is {_val} (target {_target})")
        if info["audit_flags"]:
            cats = sorted({h[1] for h in info["audit_flags"]})
            failures.append("audit flags: " + ", ".join(cats))
        if not info["faithfulness"]["ok"]:
            failures.append("faithfulness broken: " + "; ".join(info["faithfulness"]["warnings"]))
        repair_user = (
            "Your rewrite failed these checks: " + "; ".join(failures) + "\n\n"
            "Rewrite again from the ORIGINAL text below, fixing the listed checks while "
            "preserving every number, name, and quoted span. Output only the rewritten text.\n\n---\n" + text + "\n---"
        )
        try:
            repaired = client.rewrite(system, repair_user)
            calls += 1
            r_score, r_info = _score_candidate(text, repaired, genre)
            if r_score > score:
                candidate, score, info = repaired, r_score, r_info
        except Exception:
            pass  # keep first candidate; repair is best-effort within the 2-call cap
    warnings = []
    if not info["faithfulness"]["ok"]:
        warnings.append("Faithfulness check failed: " + "; ".join(info["faithfulness"]["warnings"]))
    return {
        "text": candidate,
        "warnings": warnings,
        "faithfulness": info["faithfulness"],
        "metrics": info["metrics"],
        "passed": info["passed"],
        "of": info["of"],
        "verdict": info["verdict"],
        "audit_flags": [{"line": h[0], "category": h[1], "snippet": h[2]} for h in info["audit_flags"]],
        "checks": [{"check": r[0], "value": r[2], "target": r[3], "pass": r[4]} for r in info.get("checks", [])],
        "calls_made": (getattr(client, "calls_made", 0) - _calls_start) or calls,
        "provider": getattr(client, "provider", None),
        "model": getattr(client, "model", None),
        "prompt_version": prompt_version,
    }


MAX_CALLS = 5
CHUNK_WORDS = 1000
_STRUCTURE_SUFFIX = ("\n\nExtra emphasis for this attempt: restructure sentence and paragraph patterns "
                     "more freely (merge, split, and reorder clauses) while every fact, number, name, and quote survives.")
_RHYTHM_SUFFIX = ("\n\nExtra emphasis for this attempt: vary sentence lengths widely and choose specific, "
                  "less predictable natural wording throughout. Still natural, still faithful.")


class _CapReached(Exception):
    pass


class _Budget:
    """Counts real provider calls (including client-internal retries when exposed)."""

    def __init__(self, client, cap=MAX_CALLS):
        self.client = client
        self.cap = cap
        self.local = 0
        self.start = self._count()

    def _count(self):
        for attr in ("calls_made", "calls"):
            v = getattr(self.client, attr, None)
            if isinstance(v, int):
                return v
        return 0

    def used(self):
        return max(self.local, self._count() - self.start)

    def remaining(self):
        return self.cap - self.used()

    def gen(self, system, user):
        if self.remaining() <= 0:
            raise _CapReached()
        self.local += 1
        return self.client.rewrite(system, user)


def split_chunks(text, max_words=CHUNK_WORDS):
    """Split at paragraph boundaries; each chunk at most max_words unless one
    paragraph alone exceeds it. Paragraph order preserved."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paras:
        return [text]
    chunks, cur = [], []
    cur_words = 0
    for p in paras:
        w = len(WORD.findall(p))
        if cur and cur_words + w > max_words:
            chunks.append("\n\n".join(cur))
            cur, cur_words = [p], w
        else:
            cur.append(p)
            cur_words += w
    if cur:
        chunks.append("\n\n".join(cur))
    return chunks


def _failures_for(info):
    failures = []
    if info.get("verdict") is False:
        failures.append("human-profile measure checks failing")
        for (_name, _key, _val, _target, _ok) in info.get("checks", []):
            if not _ok:
                failures.append(f"measure check failed: {_name} is {_val} (target {_target})")
    if info.get("audit_flags"):
        cats = sorted({h[1] for h in info["audit_flags"]})
        failures.append("audit flags: " + ", ".join(cats))
    faith = info.get("faithfulness") or {}
    if not faith.get("ok"):
        failures.append("faithfulness broken: " + "; ".join(faith.get("warnings", [])))
    return failures


def _record(source, candidate_text, genre, flagged=None):
    score, info = _score_candidate(source, candidate_text, genre)
    if flagged is not None:
        pres = check_unflagged_preserved(source, candidate_text, flagged)
        info["unflagged_preservation"] = pres
        if not pres["ok"]:
            score = (0, score[1], score[2])
            faith = dict(info["faithfulness"])
            faith["ok"] = False
            faith["warnings"] = list(faith.get("warnings", [])) + [
                f"{len(pres['altered_unflagged'])} unflagged sentence(s) were altered"
            ]
            info["faithfulness"] = faith
    return {"text": candidate_text, "score": score, "info": info}


def _payload_from_record(source, record, genre, budget, warnings, strength, chunks_n, all_records=None, prompt_version="rewrite-v2"):
    info = record["info"]
    faith = info["faithfulness"]
    out_warnings = list(warnings)
    if not faith["ok"]:
        out_warnings.append("Faithfulness check failed: " + "; ".join(faith.get("warnings", [])))
    return {
        "text": record["text"],
        "warnings": out_warnings,
        "faithfulness": faith,
        "unflagged_preservation": info.get("unflagged_preservation"),
        "metrics": info["metrics"],
        "passed": info["passed"],
        "of": info["of"],
        "verdict": info["verdict"],
        "audit_flags": [{"line": h[0], "category": h[1], "snippet": h[2]} for h in info["audit_flags"]],
        "checks": [{"check": r[0], "value": r[2], "target": r[3], "pass": r[4]} for r in info.get("checks", [])],
        "calls_made": budget.used(),
        "provider": getattr(budget.client, "provider", None),
        "model": getattr(budget.client, "model", None),
        "prompt_version": prompt_version,
        "strength": strength,
        "chunks": chunks_n,
        "candidates": [
            {"text": r["text"], "faithfulness_ok": r["info"]["faithfulness"]["ok"],
             "passed": r["info"]["passed"], "of": r["info"]["of"],
             "audit_flags": len(r["info"]["audit_flags"])}
            for r in (all_records or [record])
        ],
    }


def humanize_strength(text, genre="essay", client=None, strength="standard", flagged=None, max_calls=MAX_CALLS, prompt_version="rewrite-v2"):
    """Strength levels + best-of-3 selection + chunking + flagged mode.

    Hard cap of max_calls provider calls (including client-internal retries
    when the client exposes a counter). Gates-first selection: faithfulness,
    then measure pass rate, then fewest audit flags.
    """
    if client is None:
        raise ValueError("humanize_strength requires a client with .rewrite(system, user)")
    if strength not in ("light", "standard", "deep"):
        raise ValueError(f"unknown strength {strength!r}")
    words = len(WORD.findall(text))
    if words > MAX_WORDS:
        raise ValueError(f"text is {words} words; v1 limit is {MAX_WORDS}. Split it by section and run each part.")
    budget = _Budget(client, cap=max_calls)
    warnings = []
    focus = "academic" if genre in ("academic", "exam") else "general"
    user_for = lambda chunk: f"Rewrite the following {focus} text. Output only the rewritten text.\n\n---\n{chunk}\n---"  # noqa: E731

    if flagged is not None:
        flagged = [f.strip() for f in flagged if f.strip()]
        system = _system_for("standard", version=prompt_version) + (
            "\n\nFlagged-sentence mode: rewrite only the listed flagged sentences, in place. "
            "Keep every other sentence word-for-word unchanged, in the same order. Output only the full text."
        )
        listing = "\n".join(f"- {f}" for f in flagged)
        user = (f"Rewrite only these flagged sentences in the {focus} text below, in place. "
                f"Keep all other sentences word-for-word unchanged. Output only the full rewritten text.\n\n"
                f"FLAGGED SENTENCES:\n{listing}\n\nTEXT:\n---\n{text}\n---")
        record = _record(text, budget.gen(system, user), genre, flagged=flagged)
        pres = record["info"].get("unflagged_preservation", {})
        if pres.get("unmatched_flagged"):
            warnings.append(f"{len(pres['unmatched_flagged'])} flagged line(s) did not match any sentence in the text")
        return _payload_from_record(text, record, genre, budget, warnings, strength, 1, [record], prompt_version=prompt_version)

    chunks = split_chunks(text) if words > CHUNK_WORDS else [text]
    chunked = len(chunks) > 1
    outputs, records_all = [], []
    for chunk in chunks:
        if budget.remaining() <= 0:
            outputs.append(chunk)
            warnings.append("call cap reached; remaining text was left unrewritten")
            continue
        system_base = _system_for(strength, chunked=chunked, version=prompt_version)
        if chunked or words < 150 or strength == "light":
            variants = [system_base]
        elif strength == "deep":
            variants = [system_base, system_base + _STRUCTURE_SUFFIX, system_base + _RHYTHM_SUFFIX]
        else:
            variants = [system_base, system_base + _STRUCTURE_SUFFIX, system_base + _RHYTHM_SUFFIX]
        records = []
        for variant in variants:
            if budget.remaining() <= 0:
                break
            try:
                cand = budget.gen(variant, user_for(chunk))
            except _CapReached:
                break
            records.append(_record(chunk, cand, genre))
        if not records:
            outputs.append(chunk)
            warnings.append("call cap reached; a chunk was left unrewritten")
            continue
        best = max(records, key=lambda r: r["score"])
        if not chunked and strength == "deep" and budget.remaining() > 0:
            info = best["info"]
            if info["verdict"] is not True or info["audit_flags"] or not info["faithfulness"]["ok"]:
                failures = _failures_for(info)
                repair_user = (
                    "Your rewrite failed these checks: " + "; ".join(failures) + "\n\n"
                    "Rewrite again from the ORIGINAL text below, fixing the listed checks while "
                    "preserving every number, name, and quoted span. Output only the rewritten text.\n\n---\n" + chunk + "\n---"
                )
                try:
                    repaired = _record(chunk, budget.gen(system_base, repair_user), genre)
                    records.append(repaired)
                    if repaired["score"] > best["score"]:
                        best = repaired
                except _CapReached:
                    pass
        records_all.extend(records)
        outputs.append(best["text"])
    result = "\n\n".join(outputs)
    final = _record(text, result, genre)
    return _payload_from_record(text, final, genre, budget, warnings, strength, len(chunks),
                                records_all if not chunked else [final], prompt_version=prompt_version)


def humanize(text, genre="essay", intensity="standard", client=None):
    """Main entry point.

    With a client: LLM pipeline (rewrite + at most one repair).
    Without: light-edit fallback only (deletions/substitutions, no rebuild).
    The old mechanical sentence-splitting rebuild was removed: it could not
    do semantic rewrites and damaged fidelity.
    """
    words = len(WORD.findall(text))
    if words > MAX_WORDS:
        raise ValueError(f"text is {words} words; v1 limit is {MAX_WORDS}. Split it by section and run each part.")
    if client is not None and words >= 150 and intensity != "light":
        return humanize_llm(text, genre, client)["text"]
    if client is None and words >= 150 and intensity != "light":
        raise ValueError("no LLM client configured: long texts need a BYOK rewrite. "
                         "Light-edit fallback is only for texts under 150 words (or intensity='light').")
    return apply_language_fixes(text)











# --- CLI ---

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Humanize text using the Humanizer skill")
    parser.add_argument("input", help="Input file or '-' for stdin")
    parser.add_argument("--genre", choices=["essay", "academic", "exam", "creative", "business", "casual"], default="essay")
    parser.add_argument("--intensity", choices=["light", "standard", "aggressive"], default="standard")
    parser.add_argument("--json", action="store_true", help="Output JSON with metrics")
    parser.add_argument("--provider", choices=["openrouter", "openai", "anthropic", "google", "groq", "none"], default=None,
                        help="LLM provider for BYOK rewrite (default: auto-detect from env keys; 'none' forces light-edit fallback)")
    parser.add_argument("--model", default=None, help="Model id for the provider (provider default if omitted)")
    parser.add_argument("--light-fallback", action="store_true",
                        help="Allow light-edit fallback when no provider key is configured")
    parser.add_argument("--strength", choices=["light", "standard", "deep"], default=None,
                        help="Strength level: light (1 candidate), standard/deep (best-of-3, cap 5 calls)")
    parser.add_argument("--flagged", default=None,
                        help="File with flagged sentences, one per line; rewrite only those in place")
    parser.add_argument("--prompt-version", choices=["rewrite-v2", "rewrite-v3"], default="rewrite-v2",
                        help="Prompt version (v3 is experimental draft, CLI only)")
    args = parser.parse_args()

    if args.input == "-":
        text = sys.stdin.read()
    else:
        text = Path(args.input).read_text(encoding="utf-8")

    words = len(WORD.findall(text))
    result = None
    extra = {}
    if args.provider != "none" and (words >= 150 or args.flagged) and args.intensity != "light":
        from llm_client import LLMClient, LLMError, ENV_KEYS, resolve_api_key
        provider = args.provider
        if provider is None:
            for cand in ENV_KEYS:
                if resolve_api_key(cand, os.environ):
                    provider = cand
                    break
        if provider is not None:
            try:
                client = LLMClient(provider, model=args.model, api_key=resolve_api_key(provider, os.environ))
                if args.flagged:
                    flagged_lines = Path(args.flagged).read_text(encoding="utf-8").splitlines()
                    payload = humanize_strength(text, args.genre, client, strength="standard", flagged=flagged_lines, prompt_version=args.prompt_version)
                elif args.strength:
                    payload = humanize_strength(text, args.genre, client, strength=args.strength, prompt_version=args.prompt_version)
                else:
                    payload = humanize_llm(text, args.genre, client, prompt_version=args.prompt_version)
                result = payload["text"]
                extra = payload
            except (LLMError, ValueError) as e:
                print(f"error: {e}", file=sys.stderr)
                sys.exit(3)
        elif not args.light_fallback:
            print("error: no LLM provider key configured. Set OPENROUTER_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY "
                  "(BYOK), pass --provider, or use --light-fallback for a light edit only.", file=sys.stderr)
            sys.exit(3)
        elif words >= 150 and args.intensity != "light":
            print("error: --light-fallback only applies under 150 words or with --intensity light. "
                  "Configure a BYOK key for a full rewrite.", file=sys.stderr)
            sys.exit(3)
        else:
            print("warning: no LLM key configured; light-edit fallback only (no semantic rewrite).", file=sys.stderr)
    if result is None:
        try:
            result = humanize(text, args.genre, args.intensity)
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            sys.exit(3)

    if args.json:
        m, rows, passed, verdict = measure_evaluate(result, args.genre)
        hits = audit_text(result, args.genre)
        out = {
            "text": result,
            "metrics": m,
            "checks": [{"check": r[0], "value": r[2], "target": r[3], "pass": r[4]} for r in rows],
            "passed": passed, "of": len(rows), "verdict": verdict,
            "audit_flags": [{"line": h[0], "category": h[1], "snippet": h[2]} for h in hits],
            "faithfulness": check_faithfulness(text, result),
        }
        for k in ("provider", "model", "calls_made", "prompt_version", "warnings", "strength", "chunks", "unflagged_preservation"):
            if k in extra:
                out[k] = extra[k]
        if "candidates" in extra:
            out["candidates"] = [
                {"faithfulness_ok": c.get("faithfulness_ok"), "passed": c.get("passed"),
                 "of": c.get("of"), "audit_flags": c.get("audit_flags")} for c in extra["candidates"]
            ]
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        if extra.get("warnings"):
            for w in extra["warnings"]:
                print(f"warning: {w}", file=sys.stderr)
        print(result)

if __name__ == "__main__":
    main()