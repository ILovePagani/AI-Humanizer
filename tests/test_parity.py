import json, pathlib, shutil, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "humanizer" / "scripts"))
import measure, audit  # noqa: E402

FIXTURES = sorted((ROOT / "tests" / "fixtures").glob("*.txt"))
EVALS = sorted((ROOT / "evals" / "inputs").glob("*.txt"))


def _py_result(path, genre):
    text = path.read_text(encoding="utf-8")
    m, rows, passed, verdict = measure.evaluate(text, genre)
    hits = audit.audit(text, genre)
    cats = {}
    for h in hits:
        cats[h[1]] = cats.get(h[1], 0) + 1
    return {"words": m["words"], "passed": passed, "of": len(rows), "verdict": verdict,
            "audit_count": len(hits), "audit_categories": cats}


def test_web_config_copies_match_skill_config():
    for name in ("thresholds.json", "vocab.json"):
        a = json.loads((ROOT / "skills" / "humanizer" / "config" / name).read_text(encoding="utf-8"))
        b = json.loads((ROOT / "web" / "config" / name).read_text(encoding="utf-8"))
        assert a == b, name


def test_js_python_parity_on_fixtures_and_evals():
    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("node not available")
    files = FIXTURES + EVALS
    for genre in ("essay", "academic"):
        args = [node, str(ROOT / "web" / "js" / "parity-runner.js"), genre] + [str(f) for f in files]
        proc = subprocess.run(args, capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        js = {r["file"]: r for r in json.loads(proc.stdout)}
        for f in files:
            py = _py_result(f, genre)
            got = js[f.name]
            for k in ("words", "passed", "of", "verdict", "audit_count"):
                assert got[k] == py[k], (f.name, genre, k, got[k], py[k])
            assert got["audit_categories"] == py["audit_categories"], (f.name, genre)
