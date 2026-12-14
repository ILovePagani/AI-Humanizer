#!/usr/bin/env python3
"""Optional local open-detector gate (Binoculars-style perplexity ratio).

NOT required for core use and excluded from default CI. Requires the
optional `binoculars` package (or compatible local models); without it this
script exits 2 with install guidance instead of faking a score.

Purpose: a reproducible regression signal that humanized output moves
toward the human control. It is NOT a commercial detector and must never
be reported as one (see evals/benchmark-v1.md).
"""
import json
import sys
from pathlib import Path


def score_text(text):
    try:
        from binoculars import BinocularsDetector
    except ImportError:
        return None
    det = BinocularsDetector("gpt2", "falcon-7b")
    return float(det.predict(text))


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1])
    text = path.read_text(encoding="utf-8")
    s = score_text(text)
    if s is None:
        print("error: optional dependency missing. Install the local detector, e.g.:\n"
              "  pip install binoculars\n"
              "then re-run. No score was produced; this gate is optional.", file=sys.stderr)
        sys.exit(2)
    print(json.dumps({"file": str(path), "local_detector_score": s,
                      "note": "local open detector only; not a commercial detector"}))


if __name__ == "__main__":
    main()
