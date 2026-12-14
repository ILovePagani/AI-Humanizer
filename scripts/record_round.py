#!/usr/bin/env python3
"""Record one owner detector-test round and summarize medians per detector.

Usage:
  python scripts/record_round.py add --detector GPTZero --file my-essay.txt \
      --genre academic --model openrouter/free --strength deep \
      --original-pct 98 --output-pct 100 --flagged-pct 64 --naturalness 4 --notes "round 2 rescan"
  python scripts/record_round.py summary

Records append to evals/rounds.jsonl. Percentages are AI likelihood (0-100)
as reported by the detector named. Word count is counted from --file when
given, else --words. This tool only records; it never calls a detector.
"""
import argparse
import json
import re
import statistics as st
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RECORDS = ROOT / "evals" / "rounds.jsonl"
WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’-]*")


def count_words_in_file(path):
    return len(WORD_RE.findall(Path(path).read_text(encoding="utf-8")))


def _check_pct(name, value):
    if value is not None and not (0 <= value <= 100):
        raise ValueError(f"{name} must be between 0 and 100, got {value}")


def append_record(records_path, record):
    records_path = Path(records_path)
    records_path.parent.mkdir(parents=True, exist_ok=True)
    with open(records_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    return record


def load_records(records_path):
    p = Path(records_path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize(records):
    """Per-detector median/min/max over output_pct (and flagged_pct when present)."""
    out = {}
    by_detector = {}
    for r in records:
        by_detector.setdefault(r.get("detector", "?"), []).append(r)
    for det, rows in sorted(by_detector.items()):
        def stats(key):
            vals = [r[key] for r in rows if r.get(key) is not None]
            if not vals:
                return None
            return {"n": len(vals), "median": st.median(vals), "min": min(vals), "max": max(vals)}
        out[det] = {
            "rounds": len(rows),
            "output_pct": stats("output_pct"),
            "flagged_pct": stats("flagged_pct"),
            "original_pct": stats("original_pct"),
        }
    return out


def gate_verdict(original_pct, flagged_pct):
    """Phase 9 decision gate on flagged-loop point movement (computed, not eyeballed)."""
    _check_pct("original_pct", original_pct)
    _check_pct("flagged_pct", flagged_pct)
    drop = round(original_pct - flagged_pct, 2)
    if drop >= 20:
        return {"drop_points": drop, "verdict": "repair_works",
                "next_step": "Tune the flagged prompt next; repeat on a fresh 300+ word essay."}
    if drop < 10:
        return {"drop_points": drop, "verdict": "repair_insufficient",
                "next_step": "Skip further flagged tuning; run the prompt v3 A/B next."}
    return {"drop_points": drop, "verdict": "repeat_once",
            "next_step": "Repeat the flagged loop once on a second essay before deciding."}


def main():
    parser = argparse.ArgumentParser(description="Record owner detector-test rounds")
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--detector", required=True, help="e.g. GPTZero, QuillBot")
    a.add_argument("--file", default=None, help="essay file to word-count")
    a.add_argument("--words", type=int, default=None)
    a.add_argument("--genre", default="essay")
    a.add_argument("--model", default=None)
    a.add_argument("--strength", default=None, choices=["light", "standard", "deep", "flagged"])
    a.add_argument("--original-pct", type=float, default=None)
    a.add_argument("--output-pct", type=float, default=None)
    a.add_argument("--flagged-pct", type=float, default=None)
    a.add_argument("--naturalness", type=float, default=None)
    a.add_argument("--notes", default="")
    a.add_argument("--date", default=None)
    a.add_argument("--records", default=str(DEFAULT_RECORDS))
    s = sub.add_parser("summary")
    s.add_argument("--records", default=str(DEFAULT_RECORDS))
    g = sub.add_parser("gate")
    g.add_argument("--original-pct", type=float, required=True)
    g.add_argument("--flagged-pct", type=float, required=True)
    args = parser.parse_args()

    if args.cmd == "summary":
        summ = summarize(load_records(args.records))
        print(json.dumps(summ, indent=2))
        return 0

    if args.cmd == "gate":
        try:
            print(json.dumps(gate_verdict(args.original_pct, args.flagged_pct), indent=2))
            return 0
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2

    for name in ("original_pct", "output_pct", "flagged_pct"):
        try:
            _check_pct(name, getattr(args, name.replace("-", "_")))
        except ValueError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
    words = args.words
    if words is None and args.file:
        words = count_words_in_file(args.file)
    record = {
        "date": args.date or date.today().isoformat(),
        "detector": args.detector,
        "file": args.file,
        "words": words,
        "genre": args.genre,
        "model": args.model,
        "strength": args.strength,
        "original_pct": args.original_pct,
        "output_pct": args.output_pct,
        "flagged_pct": args.flagged_pct,
        "naturalness": args.naturalness,
        "notes": args.notes,
    }
    append_record(args.records, record)
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
