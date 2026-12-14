#!/usr/bin/env python3
"""Zip skills/humanizer/ as humanizer.skill (SKILL.md under a humanizer/ dir)."""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "skills" / "humanizer"
OUT = ROOT / "humanizer.skill"
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(SRC.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            z.write(p, Path("humanizer") / p.relative_to(SRC))
print(f"wrote {OUT}")
