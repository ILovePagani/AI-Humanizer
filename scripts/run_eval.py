#!/usr/bin/env python3
"""
Eval runner — automate Phase 1 evaluation pipeline.
"""
import json
import sys
import subprocess
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).parent.parent
SKILL_SCRIPTS = ROOT / "skills" / "humanizer" / "scripts"
EVAL_DIR = ROOT / "evals"
INPUTS_DIR = EVAL_DIR / "inputs"
OUTPUTS_DIR = EVAL_DIR / "outputs"
SCORES_DIR = EVAL_DIR / "scores"

def ensure_dirs():
    for d in [INPUTS_DIR, OUTPUTS_DIR, SCORES_DIR]:
        d.mkdir(parents=True, exist_ok=True)

def run_humanize(input_path: Path, output_path: Path, genre="essay", intensity="standard", provider=None, model=None):
    """Run humanize.py on input, save output. Requires a BYOK key in env for long texts."""
    cmd = [
        sys.executable, str(ROOT / "scripts" / "humanize.py"),
        str(input_path),
        "--genre", genre,
        "--intensity", intensity
    ]
    if provider:
        cmd += ["--provider", provider]
    if model:
        cmd += ["--model", model]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    if result.returncode != 0:
        print(f"  ERROR humanizing {input_path.name}: {result.stderr}")
        return False
    output_path.write_text(result.stdout.strip(), encoding="utf-8")
    return True

def run_measure(input_path: Path, genre="essay"):
    """Run measure.py on input, return parsed JSON."""
    cmd = [
        sys.executable, str(SKILL_SCRIPTS / "measure.py"),
        str(input_path),
        "--genre", genre,
        "--json"
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    if result.returncode not in (0, 1, 2):  # 0=pass, 1=fail, 2=short
        print(f"  ERROR measuring {input_path.name}: {result.stderr}")
        return None
    return json.loads(result.stdout)

def run_audit(input_path: Path, genre="essay"):
    """Run audit.py on input, return flags list."""
    cmd = [
        sys.executable, str(SKILL_SCRIPTS / "audit.py"),
        str(input_path),
        "--genre", genre
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    flags = []
    for line in result.stdout.strip().split("\n"):
        if line and not line.endswith("flag(s).") and not line == "No flags.":
            flags.append(line)
    return flags

def process_all(genre="essay", intensity="standard", provider=None, model=None):
    """Process all inputs in evals/inputs/"""
    ensure_dirs()

    input_files = sorted(INPUTS_DIR.glob("*.txt"))
    if not input_files:
        print("No input files in evals/inputs/")
        return

    print(f"Processing {len(input_files)} files...")

    summary = []
    for input_path in input_files:
        name = input_path.stem
        print(f"\n{name}...")

        # Humanize
        output_path = OUTPUTS_DIR / f"{name}_humanized.txt"
        if not run_humanize(input_path, output_path, genre, intensity, provider, model):
            continue

        # Measure
        metrics = run_measure(output_path, genre)
        if metrics is None:
            continue

        # Audit
        flags = run_audit(output_path, genre)

        # Save scores
        score_data = {
            "input": name,
            "output": output_path.name,
            "genre": genre,
            "intensity": intensity,
            "timestamp": datetime.now().isoformat(),
            "measure": metrics,
            "audit_flags": flags
        }
        score_path = SCORES_DIR / f"{name}.json"
        score_path.write_text(json.dumps(score_data, indent=2))

        # Summary
        passed = metrics.get("passed", 0)
        total = metrics.get("of", 0)
        verdict = metrics.get("verdict")
        summary.append({
            "file": name,
            "passed": passed,
            "total": total,
            "verdict": verdict,
            "audit_flags": len(flags)
        })
        print(f"  measure: {passed}/{total} {'PASS' if verdict else 'FAIL' if verdict is False else 'SHORT'}")
        print(f"  audit: {len(flags)} flags")

    # Print summary
    print("\n" + "="*60)
    print("EVAL SUMMARY")
    print("="*60)
    for s in summary:
        v = "PASS" if s["verdict"] else "FAIL" if s["verdict"] is False else "SHORT"
        print(f"  {s['file']:30s} {s['passed']}/{s['total']} {v:5s}  audit: {s['audit_flags']} flags")

    pass_count = sum(1 for s in summary if s["verdict"] is True)
    print(f"\nOverall: {pass_count}/{len(summary)} passed measure.py")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run eval pipeline")
    parser.add_argument("--genre", default="essay")
    parser.add_argument("--intensity", default="standard")
    parser.add_argument("--provider", default=None, help="LLM provider for humanize.py (default: env auto-detect)")
    parser.add_argument("--model", default=None, help="Model id for the provider")
    parser.add_argument("--ci", action="store_true", help="CI mode: exit 1 if any fail")
    args = parser.parse_args()

    process_all(args.genre, args.intensity, args.provider, args.model)

    if args.ci:
        # Check if all passed
        input_files = sorted(INPUTS_DIR.glob("*.txt"))
        all_pass = True
        for input_path in input_files:
            name = input_path.stem
            score_path = SCORES_DIR / f"{name}.json"
            if score_path.exists():
                data = json.loads(score_path.read_text())
                if data["measure"].get("verdict") is not True:
                    all_pass = False
        sys.exit(0 if all_pass else 1)