#!/usr/bin/env python3
"""Phase 6 experiment harness (offline CLI only; website untouched).

Commands:
  baseline  Score raw inputs, existing outputs, and the human control with a
            local detector. Writes JSONL records incl. worst sentences.
            python scripts/detector_experiment.py baseline [--detector auto]
                [--inputs evals/inputs] [--outputs evals/outputs]
                [--control tests/fixtures/rebuilt_automation.txt]
                [--out evals/phase6/baseline.jsonl] [--sentences]
  generate  With a BYOK key in env: rewrite each input, build a targeted
            repair from the locally flagged sentences, optionally add a
            best-of-N emphasis variant, then select gates-first.
            python scripts/detector_experiment.py generate [--detector auto]
                [--provider openrouter] [--model MODEL] [--candidates 2|3]
                [--out evals/phase6/generate.jsonl]

Selection rule (locked): faithfulness and naturalness are hard gates.
Among passing candidates the lowest local detector ai_score wins.
Naturalness is a manual owner rating; absence is recorded as assumed-pass
in experiment records and must be replaced by real blind ratings before
any result is published.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "humanizer" / "scripts"))

from local_detector import DetectorUnavailable, score_texts  # noqa: E402
from faithfulness import check_faithfulness  # noqa: E402
from measure import evaluate as measure_evaluate  # noqa: E402
from audit import audit as audit_text  # noqa: E402

NATURALNESS_FLOOR = 4.0


def worst_sentences(scored, n=5):
    """Most AI-like sentences first, per each detector's score semantics."""
    sents = scored.get("sentence_scores") or []
    det = scored.get("detector", "")
    if det in ("transformers_gpt2", "onnx_gpt2"):
        ordered = sorted(sents, key=lambda s: s["score"])  # lowest perplexity first
    elif det == "binoculars":
        ordered = sorted(sents, key=lambda s: s["score"])  # lowest raw = most AI-like (inverted convention)
    else:
        ordered = sorted(sents, key=lambda s: s["score"])
    return ordered[:n]


def select_candidate(candidates, naturalness_floor=NATURALNESS_FLOOR):
    """Gates-first selection. Pure function, unit-tested.

    Candidate keys: text, faithfulness_ok (bool), detector_ai_score (float|None),
    measure_pass_rate (float), audit_flags (int), naturalness (float|None).
    """
    considered = []
    passing = []
    for i, c in enumerate(candidates):
        failed = []
        assumed = []
        if not c.get("faithfulness_ok"):
            failed.append("faithfulness")
        nat = c.get("naturalness")
        if nat is None:
            assumed.append("naturalness not rated (assumed pass; replace with blind rating before publishing)")
        elif nat < naturalness_floor:
            failed.append("naturalness")
        considered.append({"index": i, "gate_pass": not failed, "failed_gates": failed, "assumed": assumed})
        if not failed:
            passing.append(i)
    if not passing:
        return {"selected_index": None, "considered": considered,
                "reasons": ["no candidate passed all gates"]}
    def rank(i):
        c = candidates[i]
        det = c.get("detector_ai_score")
        return (det if det is not None else float("inf"),
                -(c.get("measure_pass_rate") or 0.0),
                c.get("audit_flags") or 0)
    best = min(passing, key=rank)
    return {"selected_index": best, "considered": considered,
            "reasons": [f"candidate {best} passed gates with lowest detector score"]}


def build_targeted_repair_prompt(source, flagged_sentences):
    listing = "\n".join(f"- {s}" for s in flagged_sentences)
    return (
        "Below is a text, then a list of specific sentences from it that read as machine-generated. "
        "Rewrite ONLY those sentences, in place, keeping every number, name, quote, and fact identical "
        "and keeping all other sentences word-for-word unchanged. Vary clause structure and word choice "
        "the way a person writing this for a specific reader would. Keep normal word order and natural "
        "phrasing; do not add filler, metaphors, or unrelated detail. Output only the full rewritten text.\n\n"
        f"FLAGGED SENTENCES:\n{listing}\n\nTEXT:\n---\n{source}\n---"
    )


def score_candidate(source, text, genre, scorer):
    """scorer: callable text -> score_texts result dict."""
    scored = scorer(text)
    faith = check_faithfulness(source, text)
    _m, rows, passed, verdict = measure_evaluate(text, genre)
    hits = audit_text(text, genre)
    return {
        "text": text,
        "faithfulness_ok": faith["ok"],
        "faithfulness": faith,
        "detector_ai_score": scored.get("ai_score"),
        "detector": scored.get("detector"),
        "detector_metrics": scored.get("metrics"),
        "worst_sentences": worst_sentences(scored),
        "measure_pass_rate": (passed / len(rows)) if rows else 0.0,
        "measure_verdict": verdict,
        "audit_flags": len(hits),
        "naturalness": None,
    }


def run_generate_one(text, genre, client, scorer, system_prompt, candidates_wanted=2):
    focus = "academic" if genre in ("academic", "exam") else "general"
    first = client.rewrite(system_prompt, f"Rewrite the following {focus} text. Output only the rewritten text.\n\n---\n{text}\n---")
    cands = [score_candidate(text, first, genre, scorer)]
    flagged = [s["sentence"] for s in cands[0]["worst_sentences"]]
    if flagged:
        repaired = client.rewrite(system_prompt, build_targeted_repair_prompt(text, flagged))
        cands.append(score_candidate(text, repaired, genre, scorer))
    if candidates_wanted >= 3:
        emph = (
            system_prompt + "\nExtra emphasis for this attempt: rebuild sentence structures more freely "
            "(merge, split, and reorder clauses as long as every fact, number, name, and quote survives), "
            "choose specific plain words over generic ones, and let lengths vary widely. Still natural, still faithful."
        )
        variant = client.rewrite(emph, f"Rewrite the following {focus} text. Output only the rewritten text.\n\n---\n{text}\n---")
        cands.append(score_candidate(text, variant, genre, scorer))
    selection = select_candidate(cands)
    return {"candidates": cands, "selection": selection}


def _baseline(args):
    groups = []
    if args.inputs:
        groups.append(("raw_input", sorted(Path(args.inputs).glob("*.txt"))))
    if args.outputs:
        groups.append(("humanized_existing", sorted(Path(args.outputs).glob("*_humanized.txt"))))
    if args.control:
        groups.append(("human_control", [Path(args.control)]))
    records = []
    for group, files in groups:
        for f in files:
            text = f.read_text(encoding="utf-8")
            try:
                scored = score_texts(text, args.detector)
            except DetectorUnavailable as e:
                print(f"error: {e}", file=sys.stderr)
                return 2
            rec = {
                "file": str(f), "group": group, "detector": scored["detector"],
                "ai_score": scored.get("ai_score"), "metrics": scored.get("metrics"),
                "worst_sentences": worst_sentences(scored),
            }
            if args.sentences:
                rec["sentence_scores"] = scored.get("sentence_scores")
            records.append(rec)
            print(f"{group:20s} {f.name:40s} ai_score={rec['ai_score']}")
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        print(f"wrote {len(records)} records to {out}")
    return 0


def _generate(args):
    import os
    sys.path.insert(0, str(ROOT / "scripts"))
    from humanize import _system_for
    from llm_client import LLMClient, LLMError, ENV_KEYS, resolve_api_key
    provider = args.provider
    key = resolve_api_key(provider, os.environ)
    if not key:
        print(f"error: no key: set {ENV_KEYS.get(provider, '')} (BYOK). Nothing was generated or charged.", file=sys.stderr)
        return 3
    client = LLMClient(provider, model=args.model, api_key=key)
    system = _system_for("standard")
    scorer = lambda t: score_texts(t, args.detector)  # noqa: E731
    records = []
    in_dir = Path(args.inputs)
    for f in sorted(in_dir.glob("*.txt")):
        text = f.read_text(encoding="utf-8")
        try:
            result = run_generate_one(text, args.genre, client, scorer, system, args.candidates)
        except (LLMError, DetectorUnavailable) as e:
            print(f"error on {f.name}: {e}", file=sys.stderr)
            return 3
        cands = []
        for i, c in enumerate(result["candidates"]):
            c = dict(c)
            t = c.pop("text")
            cand_path = in_dir.parent / "phase6" / "candidates" / f"{f.stem}-c{i}.txt"
            cand_path.parent.mkdir(parents=True, exist_ok=True)
            cand_path.write_text(t, encoding="utf-8")
            c["text_file"] = str(cand_path)
            cands.append(c)
        records.append({"file": f.name, "provider": provider, "model": client.model,
                        "candidates": cands, "selection": result["selection"]})
        print(f"{f.name}: selected={result['selection']['selected_index']}")
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        print(f"wrote {len(records)} records to {out}")
    return 0


def main():
    p = argparse.ArgumentParser(description="Phase 6 detector experiment harness (offline only)")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("baseline")
    b.add_argument("--detector", default="auto")
    b.add_argument("--inputs", default=str(ROOT / "evals" / "inputs"))
    b.add_argument("--outputs", default=str(ROOT / "evals" / "outputs"))
    b.add_argument("--control", default=str(ROOT / "tests" / "fixtures" / "rebuilt_automation.txt"))
    b.add_argument("--out", default=str(ROOT / "evals" / "phase6" / "baseline.jsonl"))
    b.add_argument("--sentences", action="store_true")
    g = sub.add_parser("generate")
    g.add_argument("--detector", default="auto")
    g.add_argument("--provider", default="openrouter", choices=["openrouter", "openai", "anthropic", "google", "groq"])
    g.add_argument("--model", default=None)
    g.add_argument("--genre", default="essay")
    g.add_argument("--candidates", type=int, default=2, choices=[2, 3])
    g.add_argument("--inputs", default=str(ROOT / "evals" / "inputs"))
    g.add_argument("--out", default=str(ROOT / "evals" / "phase6" / "generate.jsonl"))
    args = p.parse_args()
    sys.exit(_baseline(args) if args.cmd == "baseline" else _generate(args))


if __name__ == "__main__":
    main()
